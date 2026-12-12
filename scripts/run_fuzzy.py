from __future__ import annotations

import argparse

from app.database import SessionLocal
from app import crud
from recsys.recommender import FuzzyMusicRecommender


def build_recommender() -> FuzzyMusicRecommender:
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
    return FuzzyMusicRecommender(catalog, ratings)


def print_separator(title: str = "") -> None:
    width = 70
    if title:
        side = (width - len(title) - 2) // 2
        print("\n" + "=" * side + f" {title} " + "=" * side)
    else:
        print("\n" + "=" * width)


def run_recommendations(
    username: str, n: int, mood: str | None, exploration: float
) -> None:
    rec = build_recommender()

    # Show user profile first
    profile, genres, heard = rec.user_profile(username)
    print_separator(f"USER PROFILE: {username}")
    print(f"  Rated tracks    : {len(heard)}")
    print(f"  Heard genres    : {', '.join(sorted(genres)) or 'none yet'}")
    print(f"  Profile vector  :")
    feature_names = [
        "danceability",
        "energy",
        "valence",
        "acousticness",
        "instrumentalness",
        "tempo_norm",
    ]
    for name, val in zip(feature_names, profile):
        bar = "█" * int(val * 20)
        print(f"    {name:<18} {val:.2f}  {bar}")

    # Get recommendations
    print_separator(f"TOP {n} RECOMMENDATIONS")
    if mood:
        print(f"  Mood: {mood}   Exploration: {exploration}")

    results = rec.recommend(username, n=n, mood=mood, exploration=exploration)

    for i, r in enumerate(results, 1):
        # Score bar
        bar_len = int(r.score / 100 * 30)
        bar = "█" * bar_len + "░" * (30 - bar_len)

        print(f"\n  {i}. {r.track['title']:<25} {r.track['artist'][:20]:<20}")
        print(
            f"     Genre: {r.track['genre']:<12}  "
            f"Popularity: {r.track['popularity']:.0f}"
        )
        print(f"     Score: [{bar}] {r.score:.1f}  ({r.label})")
        print(f"     Why:   {r.explanation}")

        # Input breakdown
        print(f"     Inputs:")
        for name, val in r.inputs.items():
            if name == "popularity":
                display = val / 100  # normalise for bar
            else:
                display = val
            mini_bar = "▓" * int(display * 10) + "░" * (10 - int(display * 10))
            unit = "/100" if name == "popularity" else ""
            print(f"       {name:<22} [{mini_bar}] {val:.2f}{unit}")


def run_explain(username: str, spotify_id: str, mood: str | None = None) -> None:
    rec = build_recommender()
    print_separator(f"EXPLANATION")
    print(rec.explain(username, spotify_id, mood=mood))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="demo000")
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--mood", default=None)
    parser.add_argument("--exploration", type=float, default=0.5)
    parser.add_argument(
        "--explain",
        nargs=2,
        metavar=("USER", "SPOTIFY_ID"),
        help="Explain a specific track for a user",
    )
    args = parser.parse_args()

    if args.explain:
        run_explain(args.explain[0], args.explain[1], mood=args.mood)
    else:
        run_recommendations(args.user, args.n, args.mood, args.exploration)


if __name__ == "__main__":
    main()
