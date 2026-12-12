from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import random
from recsys import features as F
from recsys.fuzzy_system import build_engine

MAX_CANDIDATES = 300
EXTRA_RANDOM = 100


@dataclass
class Recommendation:
    track: dict
    score: float
    inputs: dict[str, float]
    explanation: str
    label: str


class FuzzyMusicRecommender:
    LABEL_THRESHOLDS = [
        (76, "VeryHigh"),
        (58, "High"),
        (42, "Medium"),
        (25, "Low"),
        (0, "Reject"),
    ]

    def __init__(self, catalog: list[dict], ratings: dict[str, dict[str, float]]):
        self.catalog = catalog
        self.by_id = {t["spotify_id"]: t for t in catalog}
        self.ratings = ratings
        self.engine = build_engine()

    def user_profile(self, username: str, like_threshold: float = 3.5):

        user_ratings = self.ratings.get(username, {})
        heard_ids = set(user_ratings.keys())
        liked = [
            self.by_id[tid]
            for tid, score in user_ratings.items()
            if score >= like_threshold and tid in self.by_id
        ]

        heard_genres = {
            self.by_id[tid]["genre"]
            for tid in heard_ids
            if tid in self.by_id and "genre" in self.by_id[tid]
        }

        return F.profile_vector(liked), heard_genres, heard_ids

    def _linguistic_label(self, score: float) -> str:
        for threshold, label in self.LABEL_THRESHOLDS:
            if score >= threshold:
                return label
        return "Reject"

    def _adjust_novelty(self, raw: float, exploration: float) -> float:
        adjusted = raw - (exploration - 0.5) * 0.4
        return float(np.clip(adjusted, 0.0, 1.0))

    def score_track(
        self,
        username: str,
        track: dict,
        profile: np.ndarray,
        heard_genres: set[str],
        heard_ids: set[str],
        mood: str | None = None,
        exploration: float = 0.5,
    ) -> Recommendation:

        raw_nov = F.novelty(
            profile, track, heard_genres, track["spotify_id"] in heard_ids
        )
        adj_nov = self._adjust_novelty(raw_nov, exploration)
        inputs = {
            "content_similarity": F.content_similarity(profile, track),
            "social_signal": F.social_signal(
                username, track["spotify_id"], self.ratings
            ),
            "mood_match": F.mood_match(track, mood),
            "novelty": adj_nov,
            "popularity": float(track.get("popularity", 0.0)),
        }
        result = self.engine.infer(inputs)
        labels = []
        for rule, _ in result.top_rules(3):
            if rule.label and rule.label not in labels:
                labels.append(rule.label)
        explanation = "; ".join(labels[:2]) if labels else "matches general criteria"

        label = self._linguistic_label(result.crisp_value)

        return Recommendation(
            track=track,
            score=round(result.crisp_value, 2),
            inputs={k: round(v, 3) for k, v in inputs.items()},
            explanation=explanation,
            label=label,
        )

    def recommend(
        self,
        username: str,
        n: int = 10,
        mood: str | None = None,
        exploration: float = 0.5,
        exclude_heard: bool = False,
    ) -> list[Recommendation]:
        profile, heard_genres, heard_ids = self.user_profile(username)
        candidates = [
            t
            for t in self.catalog
            if not (exclude_heard and t["spotify_id"] in heard_ids)
        ]
        if len(candidates) > MAX_CANDIDATES + EXTRA_RANDOM:
            ranked = sorted(
                candidates, key=lambda t: F.content_similarity(profile, t), reverse=True
            )
            rng = random.Random(username)
            rest = ranked[MAX_CANDIDATES:]
            candidates = ranked[:MAX_CANDIDATES] + rng.sample(rest, EXTRA_RANDOM)

        scored = [
            self.score_track(
                username=username,
                track=t,
                profile=profile,
                heard_genres=heard_genres,
                heard_ids=heard_ids,
                mood=mood,
                exploration=exploration,
            )
            for t in candidates
        ]

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:n]

    def explain(self, username: str, spotify_id: str, mood: str | None = None) -> str:
        track = self.by_id.get(spotify_id)
        if not track:
            return f"Track {spotify_id} not found."

        profile, heard_genres, heard_ids = self.user_profile(username)
        rec = self.score_track(
            username=username,
            track=track,
            profile=profile,
            heard_genres=heard_genres,
            heard_ids=heard_ids,
            mood=mood,
        )

        res = self.engine.infer(rec.inputs)
        top_rules = res.top_rules(3)

        lines = [
            f'"{track.get("title", "")}" — {track.get("artist", "")} ({track.get("genre", "")})',
            f"Score: {rec.score:.1f} / 100  →  {rec.label}",
            "",
            "Inputs:",
        ]
        for k, v in rec.inputs.items():
            lines.append(f"  {k:<20} {v:.2f}")

        lines.extend(["", "Top fired rules:"])
        for rule, strength in top_rules:
            lines.append(f"  [{strength:.2f}]  {rule.as_text()}")

        return "\n".join(lines)
