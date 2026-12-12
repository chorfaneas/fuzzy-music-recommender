from __future__ import annotations
import numpy as np

FEATURES = [
    "danceability",
    "energy",
    "valence",
    "acousticness",
    "instrumentalness",
    "tempo_norm",
]

FEATURE_WEIGHTS = np.array([1.0, 1.2, 1.2, 0.8, 0.6, 0.7])

MOOD_TARGETS: dict[str, tuple[float, float]] = {
    "happy": (0.85, 0.75),
    "relaxed": (0.55, 0.25),
    "melancholic": (0.20, 0.30),
    "energetic": (0.70, 0.95),
    "focused": (0.45, 0.40),
}


def track_vector(track: dict) -> np.ndarray:
    return np.array([float(track[f]) for f in FEATURES], dtype=float)


def profile_vector(liked_tracks: list[dict]) -> np.ndarray:
    if not liked_tracks:
        return np.full(len(FEATURES), 0.5, dtype=float)
    vectors = [track_vector(t) for t in liked_tracks]
    return np.mean(vectors, axis=0)


def content_similarity(profile: np.ndarray, track: dict) -> float:

    diff = (profile - track_vector(track)) * FEATURE_WEIGHTS
    distance = float(np.linalg.norm(diff))
    max_dist = float(np.linalg.norm(FEATURE_WEIGHTS))
    similarity = 1.0 - distance / max_dist
    return float(np.clip(similarity, 0.0, 1.0))


def mood_match(track: dict, mood: str | None) -> float:

    if not mood or mood.lower() not in MOOD_TARGETS:
        return 0.5

    target_v, target_e = MOOD_TARGETS[mood.lower()]
    v = float(track.get("valence", 0.5))
    e = float(track.get("energy", 0.5))

    distance = float(np.sqrt((v - target_v) ** 2 + (e - target_e) ** 2))
    max_dist = float(np.sqrt(2.0))
    similarity = 1.0 - (distance / max_dist)
    return float(np.clip(similarity, 0.0, 1.0))


def novelty(
    profile: np.ndarray,
    track: dict,
    heard_genres: set[str],
    already_heard: bool = False,
) -> float:
    if already_heard:
        return 0.0

    base_nov = 1.0 - content_similarity(profile, track)
    track_genre = track.get("genre", "")

    # Προσθήκη bonus 0.20 εάν το είδος ΔΕΝ έχει ακουστεί ακόμα
    if track_genre and (track_genre not in heard_genres):
        base_nov += 0.20

    return float(np.clip(base_nov, 0.0, 1.0))


def social_signal(
    target_user: str,
    track_id: str,
    ratings: dict[str, dict[str, float]],
    k: int = 10,
    min_rating: float = 3.5,
) -> float:
    target_ratings = ratings.get(target_user, {})
    if not target_ratings:
        return 0.3

    neighbours: list[tuple[float, float]] = []

    for other_user, other_ratings in ratings.items():
        if other_user == target_user:
            continue
        if track_id not in other_ratings:
            continue

        common = set(target_ratings.keys()) & set(other_ratings.keys())
        if not common:
            continue

        # Cosine similarity πάνω στα κοινά τραγούδια
        a = np.array([target_ratings[tid] for tid in common], dtype=float)
        b = np.array([other_ratings[tid] for tid in common], dtype=float)

        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0.0 or norm_b == 0.0:
            continue

        sim = float(np.dot(a, b) / (norm_a * norm_b))

        # Φιλτράρουμε μόνο όσους έχουν βαθμολογήσει θετικά το κομμάτι (>= min_rating)
        # ή έχουν θετική ομοιότητα
        track_score = float(other_ratings[track_id])
        if sim > 0.0 and track_score >= min_rating:
            neighbours.append((sim, track_score))

    if not neighbours:
        return 0.3

    neighbours.sort(key=lambda item: item[0], reverse=True)
    top_k = neighbours[:k]

    sum_sim = sum(sim for sim, _ in top_k)
    if sum_sim == 0.0:
        return 0.3

    weighted_score = sum(sim * score for sim, score in top_k) / sum_sim
    normalized_score = (weighted_score - 1.0) / 4.0
    normalized_score = float(np.clip(normalized_score, 0.0, 1.0))
    k_found = len(top_k)
    shrinkage = k_found / (k_found + 1.0) if k_found < k else 1.0

    return float(np.clip(normalized_score * shrinkage, 0.0, 1.0))
