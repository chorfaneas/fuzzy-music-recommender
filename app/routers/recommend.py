from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import crud
from app.database import get_db
from recsys.recommender import FuzzyMusicRecommender

router = APIRouter(prefix="/api/recommend", tags=["recommendations"])
VALID_MOODS = {"happy", "relaxed", "melancholic", "energetic", "focused"}


def _build_recommender(db: Session) -> FuzzyMusicRecommender:
    tracks = crud.get_all_tracks(db)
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
            "tempo_norm": getattr(t, "tempo_norm", getattr(t, "tempo", 0.5)),
            "popularity": t.popularity,
        }
        for t in tracks
    ]
    ratings = crud.get_ratings_dict(db)
    return FuzzyMusicRecommender(catalog, ratings)


@router.get("/{username}")
def get_recommendations(
    username: str,
    n: int = 10,
    mood: str | None = None,
    exploration: float = 0.5,
    db: Session = Depends(get_db),
):
    if mood and mood not in VALID_MOODS:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown mood '{mood}'. Valid: {sorted(VALID_MOODS)}",
        )
    if not (0.0 <= exploration <= 1.0):
        raise HTTPException(status_code=422, detail="exploration must be in [0, 1]")

    rec = _build_recommender(db)
    results = rec.recommend(username, n=min(n, 50), mood=mood, exploration=exploration)

    return {
        "user": username,
        "mood": mood,
        "exploration": exploration,
        "count": len(results),
        "recommendations": [
            {
                "rank": i + 1,
                "spotify_id": r.track["spotify_id"],
                "title": r.track["title"],
                "artist": r.track["artist"],
                "genre": r.track["genre"],
                "label": r.label,
                "explanation": r.explanation,
                "inputs": {k: round(v, 3) for k, v in r.inputs.items()},
            }
            for i, r in enumerate(results)
        ],
    }


@router.get("/{username}/explain/{spotify_id}")
def explain_recommendation(
    username: str,
    spotify_id: str,
    mood: str | None = None,
    db: Session = Depends(get_db),
):
    user = crud.get_user_by_username(db, username)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{username}' not found")

    track = crud.get_track_by_spotify_id(db, spotify_id)
    if not track:
        raise HTTPException(
            status_code=404, detail=f"Track with Spotify ID '{spotify_id}' not found"
        )
    rec = _build_recommender(db)
    return {"explanation": rec.explain(username, spotify_id, mood=mood)}


@router.get("/{username}/why/{spotify_id}")
def why_recommendation(
    username: str,
    spotify_id: str,
    mood: str | None = None,
    exploration: float = 0.5,
    db: Session = Depends(get_db),
):

    if mood and mood not in VALID_MOODS:
        raise HTTPException(status_code=422, detail="Unknown mood")
    if not crud.get_user_by_username(db, username):
        raise HTTPException(status_code=404, detail="User not found")

    rec = _build_recommender(db)
    track = rec.by_id.get(spotify_id)
    if track is None:
        raise HTTPException(status_code=404, detail="Track not found")

    profile, genres, heard = rec.user_profile(username)
    r = rec.score_track(username, track, profile, genres, heard, mood, exploration)
    result = rec.engine.infer(r.inputs)

    return {
        "title": track["title"],
        "artist": track["artist"],
        "genre": track["genre"],
        "score": round(r.score, 1),
        "label": r.label,
        "explanation": r.explanation,
        "inputs": {k: round(v, 3) for k, v in r.inputs.items()},
        "fuzzified": {
            var: {term: round(deg, 2) for term, deg in terms.items() if deg > 0}
            for var, terms in result.fuzzified.items()
        },
        "rules": [
            {
                "text": rule.as_text(),
                "label": rule.label,
                "strength": round(strength, 2),
                "consequent": rule.consequent,
            }
            for rule, strength in result.top_rules(3)
        ],
        "curve": [round(float(v), 3) for v in result.aggregated_output[::5]],
        "centroid": round(result.crisp_value, 1),
    }
