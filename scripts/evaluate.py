from __future__ import annotations

import argparse
import csv
import math
import random
import statistics
import time
from pathlib import Path

from app import crud
from app.database import SessionLocal
from recsys import features as F
from recsys.recommender import FuzzyMusicRecommender

K = 10
LIKE_THRESHOLD = 4.0

records: list[tuple[str, str, str, float]] = []  # (experiment, system, metric, value)


# --------------------------------------------------------------------- data


def load_data() -> tuple[list[dict], dict[str, dict[str, float]]]:
    with SessionLocal() as db:
        tracks = crud.get_all_tracks(db)
        ratings = crud.get_ratings_dict(db)
    catalog = [
        {
            "spotify_id": t.spotify_id,
            "title": t.title,
            "artist": t.artist,
            "genre": t.genre,
            "danceability": t.danceability,
            "energy": t.energy,
            "valence": t.valence,
            "acousticness": t.acousticness,
            "instrumentalness": t.instrumentalness,
            "tempo_norm": t.tempo_norm,
            "popularity": t.popularity,
        }
        for t in tracks
    ]
    return catalog, ratings


def split_ratings(ratings, test_frac, min_ratings, rng):
    train: dict[str, dict[str, float]] = {}
    test: dict[str, dict[str, float]] = {}
    for user in sorted(ratings):
        items = sorted(ratings[user])
        if len(items) < min_ratings:
            train[user] = dict(ratings[user])
            continue
        n_test = max(2, round(len(items) * test_frac))
        hidden = set(rng.sample(items, n_test))
        train[user] = {i: s for i, s in ratings[user].items() if i not in hidden}
        test[user] = {i: ratings[user][i] for i in hidden}
    return train, test


# ----------------------------------------------------------------- systems


def build_systems(rng: random.Random) -> dict:
    def random_scorer(rec, user, tracks, profile, genres, heard):
        return [rng.random() for _ in tracks]

    def popularity_scorer(rec, user, tracks, profile, genres, heard):
        return [t["popularity"] for t in tracks]

    def content_scorer(rec, user, tracks, profile, genres, heard):
        return [F.content_similarity(profile, t) for t in tracks]

    def fuzzy_scorer(rec, user, tracks, profile, genres, heard):
        return [rec.score_track(user, t, profile, genres, heard).score for t in tracks]

    return {
        "Random": random_scorer,
        "Popularity": popularity_scorer,
        "Content-only": content_scorer,
        "Fuzzy": fuzzy_scorer,
    }


def top_k(scorer, rec, user, candidates, k=K) -> list[dict]:
    profile, genres, heard = rec.user_profile(user)
    cands = [t for t in candidates if t["spotify_id"] not in heard]
    scores = scorer(rec, user, cands, profile, genres, heard)
    order = sorted(range(len(cands)), key=lambda i: scores[i], reverse=True)
    return [cands[i] for i in order[:k]]


# ------------------------------------------------------------ experiment 1


def evaluate_holdout(rec, catalog, full_ratings, test, systems, n_negatives, rng):
    results = {n: {"precision": [], "recall": [], "hit_rate": []} for n in systems}
    relevant_counts, skipped = [], 0

    for user, held in test.items():
        relevant = {i for i, s in held.items() if s >= LIKE_THRESHOLD}
        if not relevant:
            skipped += 1
            continue
        relevant_counts.append(len(relevant))

        rated = set(full_ratings[user])
        unrated = [t for t in catalog if t["spotify_id"] not in rated]
        pool = [rec.by_id[i] for i in held] + rng.sample(unrated, n_negatives)
        rng.shuffle(pool)  # avoid tie-break bias

        profile, genres, heard = rec.user_profile(user)
        for name, scorer in systems.items():
            scores = scorer(rec, user, pool, profile, genres, heard)
            ranked = [
                t
                for _, t in sorted(zip(scores, pool), key=lambda p: p[0], reverse=True)
            ]
            hits = sum(1 for t in ranked[:K] if t["spotify_id"] in relevant)
            results[name]["precision"].append(hits / K)
            results[name]["recall"].append(hits / len(relevant))
            results[name]["hit_rate"].append(1.0 if hits else 0.0)

    meta = {
        "users": len(relevant_counts),
        "skipped": skipped,
        "avg_relevant": statistics.mean(relevant_counts) if relevant_counts else 0,
        "pool_size": n_negatives
        + round(statistics.mean(len(h) for h in test.values())),
    }
    return results, meta


# ------------------------------------------------------------ experiment 2


def evaluate_full_ranking(rec, users, candidates, systems):
    out = {}
    for name, scorer in systems.items():
        if name == "Random":
            continue
        genres_per_list, pops, seen = [], [], set()
        for n, user in enumerate(users, 1):
            print(f"   {name}: user {n}/{len(users)}", end="\r", flush=True)
            top = top_k(scorer, rec, user, candidates)
            genres_per_list.append(len({t["genre"] for t in top}))
            pops.append(statistics.mean(t["popularity"] for t in top))
            seen.update(t["spotify_id"] for t in top)
        out[name] = {
            "diversity": statistics.mean(genres_per_list),
            "coverage": len(seen) / len(candidates),
            "avg_popularity": statistics.mean(pops),
        }
        print(" " * 50, end="\r")
    return out


# ------------------------------------------------------------ experiment 3


def exploration_study(rec, users, candidates):
    levels = (0.0, 0.5, 1.0)
    lists: dict[float, dict[str, set]] = {e: {} for e in levels}
    stats = {e: {"diversity": [], "raw_novelty": []} for e in levels}

    for e in levels:
        for n, user in enumerate(users, 1):
            print(f"   exploration={e}: user {n}/{len(users)}", end="\r", flush=True)
            profile, genres, heard = rec.user_profile(user)
            cands = [t for t in candidates if t["spotify_id"] not in heard]
            recs = [
                rec.score_track(user, t, profile, genres, heard, None, e) for t in cands
            ]
            recs.sort(key=lambda r: r.score, reverse=True)
            top = recs[:K]
            lists[e][user] = {r.track["spotify_id"] for r in top}
            stats[e]["diversity"].append(len({r.track["genre"] for r in top}))
            stats[e]["raw_novelty"].append(
                statistics.mean(F.novelty(profile, r.track, genres) for r in top)
            )
    print(" " * 50, end="\r")

    rows = []
    for e in levels:
        overlap = statistics.mean(len(lists[e][u] & lists[0.5][u]) / K for u in users)
        rows.append(
            (
                e,
                statistics.mean(stats[e]["diversity"]),
                statistics.mean(stats[e]["raw_novelty"]),
                overlap,
            )
        )
    return rows


# ---------------------------------------------------------------- printing


def se(values: list[float]) -> float:
    return statistics.stdev(values) / math.sqrt(len(values)) if len(values) > 1 else 0.0


def print_table(title, header, rows):
    print(f"\n{title}")
    widths = [max(len(str(x)) for x in col) for col in zip(header, *rows)]
    fmt = lambda r: "  ".join(str(c).ljust(w) for c, w in zip(r, widths))
    print(fmt(header))
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print(fmt(r))


def main() -> None:
    p = argparse.ArgumentParser(description="Evaluate the fuzzy recommender.")
    p.add_argument("--test-frac", type=float, default=0.25)
    p.add_argument("--min-ratings", type=int, default=8)
    p.add_argument("--negatives", type=int, default=99)
    p.add_argument("--users", type=int, default=20, help="users for full-ranking runs")
    p.add_argument("--catalog-size", type=int, default=1000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--exploration-study", action="store_true")
    args = p.parse_args()

    rng = random.Random(args.seed)
    t0 = time.perf_counter()

    catalog, ratings = load_data()
    train, test = split_ratings(ratings, args.test_frac, args.min_ratings, rng)
    rec = FuzzyMusicRecommender(catalog, train)
    systems = build_systems(rng)

    print(
        f"Catalog: {len(catalog)} tracks | users with ratings: {len(ratings)} "
        f"| users with a test split: {len(test)} | seed: {args.seed}"
    )

    # --- Experiment 1 ---
    print("\n[1/3] Hold-out ranking (hidden liked tracks hidden among random ones)...")
    res, meta = evaluate_holdout(
        rec, catalog, ratings, test, systems, args.negatives, rng
    )
    rows = []
    for name, m in res.items():
        rows.append(
            (
                name,
                f"{statistics.mean(m['precision']):.3f} ± {se(m['precision']):.3f}",
                f"{statistics.mean(m['recall']):.3f} ± {se(m['recall']):.3f}",
                f"{statistics.mean(m['hit_rate']):.3f}",
            )
        )
        for metric, vals in m.items():
            records.append(("holdout", name, metric, statistics.mean(vals)))
    print_table(
        f"Hold-out results (n={meta['users']} users, pool ≈ {meta['pool_size']} tracks, "
        f"{meta['avg_relevant']:.1f} liked tracks hidden per user, mean ± s.e.)",
        ("System", f"Precision@{K}", f"Recall@{K}", f"HitRate@{K}"),
        rows,
    )

    # --- Experiment 2 ---
    users = sorted(test)[: args.users]
    candidates = rng.sample(catalog, min(args.catalog_size, len(catalog)))
    print(
        f"\n[2/3] Full ranking: {len(users)} users x {len(candidates)} candidate tracks..."
    )
    full = evaluate_full_ranking(rec, users, candidates, systems)
    rows = []
    for name, m in full.items():
        rows.append(
            (
                name,
                f"{m['diversity']:.2f}",
                f"{m['coverage']:.3f}",
                f"{m['avg_popularity']:.1f}",
            )
        )
        for metric, v in m.items():
            records.append(("full_ranking", name, metric, v))
    print_table(
        "Full-ranking results",
        ("System", "Diversity (genres/top-10)", "Coverage", "Avg popularity"),
        rows,
    )

    # --- Experiment 3 ---
    if args.exploration_study:
        print(f"\n[3/3] Exploration slider study ({len(users)} users)...")
        rows = exploration_study(rec, users, candidates)
        for e, div, nov, ov in rows:
            records.append(("exploration", f"e={e}", "diversity", div))
            records.append(("exploration", f"e={e}", "raw_novelty", nov))
            records.append(("exploration", f"e={e}", "overlap_with_0.5", ov))
        print_table(
            "Effect of the exploration slider (fuzzy system)",
            ("Exploration", "Diversity", "Raw novelty", "Overlap with 0.5 list"),
            [(e, f"{d:.2f}", f"{n:.3f}", f"{o:.2f}") for e, d, n, o in rows],
        )
    else:
        print("\n[3/3] Skipped (add --exploration-study to run it).")

    out = Path("output")
    out.mkdir(exist_ok=True)
    with open(out / "evaluation.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(("experiment", "system", "metric", "value"))
        w.writerows(records)

    print(f"\nSaved output/evaluation.csv  ({time.perf_counter() - t0:.0f}s total)")
    print("\nHOW TO READ THESE NUMBERS")
    print(" - Coverage is relative to the sampled candidate set, not the full catalog.")
    print(
        " - Demo ratings are synthetic (genre-biased), so these figures check that the"
    )
    print("   system recovers a user's genre taste. They say little about real users.")


if __name__ == "__main__":
    main()
