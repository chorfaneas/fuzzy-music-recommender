from __future__ import annotations
from app.auth_utils import hash_password
import argparse
import random
import sys
from pathlib import Path
import pandas as pd
from sqlalchemy import func, select
from app.database import Base, SessionLocal, engine
from app.models import Rating, Track, User

TEMPO_MIN, TEMPO_MAX = 50.0, 200.0

REQUIRED_COLUMNS = [
    "track_id",
    "track_name",
    "artists",
    "track_genre",
    "popularity",
    "danceability",
    "energy",
    "valence",
    "acousticness",
    "instrumentalness",
    "tempo",
]


def normalise_tempo(bpm: float) -> float:

    scaled = (bpm - TEMPO_MIN) / (TEMPO_MAX - TEMPO_MIN)
    return float(min(max(scaled, 0.0), 1.0))


def load_tracks(csv_path: Path, limit: int) -> list[dict]:

    df = pd.read_csv(csv_path)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SystemExit(f"CSV is missing columns: {missing}")

    df = df[REQUIRED_COLUMNS].dropna()
    df = df.drop_duplicates(subset="track_id")
    if len(df) > limit:
        df = df.sample(limit, random_state=42)

    rows = []
    for row in df.itertuples(index=False):
        rows.append(
            {
                "spotify_id": str(row.track_id),
                "title": str(row.track_name)[:300],
                "artist": str(row.artists).split(";")[0][:300],
                "genre": str(row.track_genre),
                "danceability": float(row.danceability),
                "energy": float(row.energy),
                "valence": float(row.valence),
                "acousticness": float(row.acousticness),
                "instrumentalness": float(row.instrumentalness),
                "tempo_norm": normalise_tempo(float(row.tempo)),
                "popularity": float(row.popularity),
            }
        )
    return rows


def seed_users_and_ratings(db, n_users: int, seed: int = 42) -> None:

    rng = random.Random(seed)

    genres = db.scalars(select(Track.genre).distinct()).all()
    tracks_by_genre: dict[str, list[int]] = {}
    for genre in genres:
        ids = db.scalars(select(Track.id).where(Track.genre == genre).limit(200)).all()
        if ids:
            tracks_by_genre[genre] = list(ids)

    available = list(tracks_by_genre)
    if not available:
        raise SystemExit("No tracks in database; seed tracks first.")

    all_ids = [tid for ids in tracks_by_genre.values() for tid in ids]
    ratings: list[dict] = []

    for i in range(n_users):
        user = User(
            username=f"demo{i:03d}",
            display_name=f"Demo User {i}",
            exploration=round(rng.uniform(0.2, 0.8), 2),
            password_hash=hash_password("demo123"),
        )
        db.add(user)
        db.flush()

        favourites = rng.sample(available, min(len(available), rng.choice([1, 2])))
        rated: set[int] = set()

        for genre in favourites:
            pool = tracks_by_genre[genre]
            for track_id in rng.sample(pool, min(len(pool), rng.randint(8, 16))):
                rated.add(track_id)
                ratings.append(
                    {
                        "user_id": user.id,
                        "track_id": track_id,
                        "score": round(min(5.0, max(1.0, rng.gauss(4.2, 0.7))), 1),
                    }
                )

        for track_id in rng.sample(all_ids, rng.randint(4, 10)):
            if track_id in rated:
                continue
            rated.add(track_id)
            ratings.append(
                {
                    "user_id": user.id,
                    "track_id": track_id,
                    "score": round(min(5.0, max(1.0, rng.gauss(2.6, 0.9))), 1),
                }
            )

    db.bulk_insert_mappings(Rating, ratings)
    db.commit()
    print(f"Inserted {n_users} users and {len(ratings)} ratings.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the music database.")
    parser.add_argument("--csv", type=Path, default=Path("data/raw/dataset.csv"))
    parser.add_argument("--tracks", type=int, default=8000)
    parser.add_argument("--users", type=int, default=60)
    parser.add_argument("--reset", action="store_true", help="drop all tables first")
    args = parser.parse_args()

    if not args.csv.exists():
        sys.exit(f"CSV not found: {args.csv}")

    if args.reset:
        Base.metadata.drop_all(engine)
        print("Dropped existing tables.")

    Base.metadata.create_all(engine)

    with SessionLocal() as db:
        existing = db.scalar(select(func.count()).select_from(Track))
        if existing:
            sys.exit(f"Database already has {existing} tracks. Use --reset to rebuild.")

        rows = load_tracks(args.csv, args.tracks)
        db.bulk_insert_mappings(Track, rows)
        db.commit()
        print(f"Inserted {len(rows)} tracks.")

        seed_users_and_ratings(db, args.users)


if __name__ == "__main__":
    main()
