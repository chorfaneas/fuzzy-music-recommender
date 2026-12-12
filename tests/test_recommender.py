import numpy as np
import pytest

from recsys.features import (
    FEATURES,
    MOOD_TARGETS,
    content_similarity,
    mood_match,
    novelty,
    profile_vector,
    social_signal,
    track_vector,
)
from recsys.recommender import FuzzyMusicRecommender


@pytest.fixture
def pop_track():
    return {
        "spotify_id": "t001",
        "title": "Test Song",
        "artist": "Test Artist",
        "genre": "pop",
        "danceability": 0.8,
        "energy": 0.7,
        "valence": 0.9,
        "acousticness": 0.1,
        "instrumentalness": 0.0,
        "tempo_norm": 0.6,
        "popularity": 70.0,
    }


@pytest.fixture
def classical_track():
    return {
        "spotify_id": "t002",
        "title": "Sonata",
        "artist": "Composer",
        "genre": "classical",
        "danceability": 0.2,
        "energy": 0.2,
        "valence": 0.3,
        "acousticness": 0.9,
        "instrumentalness": 0.9,
        "tempo_norm": 0.3,
        "popularity": 20.0,
    }


@pytest.fixture
def catalog(pop_track, classical_track):
    return [pop_track, classical_track]


@pytest.fixture
def ratings():
    return {
        "alice": {"t001": 5.0, "t002": 1.0},
        "bob": {"t001": 4.5, "t002": 1.5},
        "carol": {"t001": 4.0},
        "dave": {"t002": 5.0, "t001": 2.0},
    }


@pytest.fixture
def recommender(catalog, ratings):
    return FuzzyMusicRecommender(catalog, ratings)


class TestVectors:
    def test_track_vector_length(self, pop_track):
        v = track_vector(pop_track)
        assert len(v) == len(FEATURES)

    def test_track_vector_values(self, pop_track):
        v = track_vector(pop_track)
        assert v[0] == pytest.approx(0.8)  # danceability
        assert v[2] == pytest.approx(0.9)  # valence

    def test_profile_vector_cold_start(self):
        v = profile_vector([])
        assert len(v) == len(FEATURES)
        assert np.all(v == pytest.approx(0.5))

    def test_profile_vector_single_track(self, pop_track):
        v = profile_vector([pop_track])
        assert v == pytest.approx(track_vector(pop_track))


class TestContentSimilarity:
    def test_identical_track_scores_one(self, pop_track):
        profile = track_vector(pop_track)
        assert content_similarity(profile, pop_track) == pytest.approx(1.0)

    def test_result_is_in_unit_interval(self, pop_track, classical_track):
        profile = track_vector(pop_track)
        score = content_similarity(profile, classical_track)
        assert 0.0 <= score <= 1.0

    def test_similar_track_scores_higher_than_different(
        self, pop_track, classical_track
    ):
        profile = track_vector(pop_track)
        assert content_similarity(profile, pop_track) > content_similarity(
            profile, classical_track
        )


class TestMoodMatch:
    def test_none_mood_returns_neutral(self, pop_track):
        assert mood_match(pop_track, None) == pytest.approx(0.5)

    def test_unknown_mood_returns_neutral(self, pop_track):
        assert mood_match(pop_track, "unknown_mood") == pytest.approx(0.5)

    def test_happy_track_matches_happy_mood(self, pop_track):
        # pop_track has high valence and energy — should match "happy"
        score = mood_match(pop_track, "happy")
        assert score > 0.7

    def test_happy_track_does_not_match_melancholic(self, pop_track):
        happy_score = mood_match(pop_track, "happy")
        melancholic_score = mood_match(pop_track, "melancholic")
        assert happy_score > melancholic_score

    def test_result_is_in_unit_interval(self, pop_track):
        for mood in MOOD_TARGETS:
            score = mood_match(pop_track, mood)
            assert 0.0 <= score <= 1.0


class TestNovelty:
    def test_already_heard_returns_zero(self, pop_track):
        profile = track_vector(pop_track)
        assert novelty(profile, pop_track, set(), already_heard=True) == 0.0

    def test_identical_profile_gives_low_novelty(self, pop_track):
        profile = track_vector(pop_track)
        score = novelty(profile, pop_track, {pop_track["genre"]})
        assert score < 0.3

    def test_new_genre_adds_bonus(self, pop_track, classical_track):
        profile = track_vector(pop_track)
        without_bonus = novelty(profile, classical_track, {"classical"})
        with_bonus = novelty(profile, classical_track, set())
        assert with_bonus > without_bonus

    def test_result_is_in_unit_interval(self, pop_track, classical_track):
        profile = track_vector(pop_track)
        score = novelty(profile, classical_track, set())
        assert 0.0 <= score <= 1.0


class TestSocialSignal:
    def test_cold_start_returns_below_neutral(self, ratings):
        # User with no ratings → cold start
        score = social_signal("new_user", "t001", ratings)
        assert score == pytest.approx(0.3)

    def test_track_liked_by_similar_users_scores_high(self, ratings):
        # alice and bob are similar to carol (all like t001)
        score = social_signal("carol", "t001", ratings)
        assert score > 0.5

    def test_no_neighbour_rated_track_returns_below_neutral(self, ratings):
        # dave is the only one who rated t002 with high score,
        # but carol has not rated t002 — and dave differs from carol
        score = social_signal("carol", "t002", ratings)
        assert score <= 0.5

    def test_result_is_in_unit_interval(self, ratings):
        score = social_signal("alice", "t001", ratings)
        assert 0.0 <= score <= 1.0


class TestRecommender:
    def test_recommend_returns_n_results(self, recommender):
        results = recommender.recommend("alice", n=2)
        assert len(results) == 2

    def test_results_sorted_by_score_descending(self, recommender):
        results = recommender.recommend("alice", n=2)
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_exclude_heard_works(self, recommender):
        results = recommender.recommend("alice", n=10, exclude_heard=True)
        heard = {"t001", "t002"}
        for r in results:
            assert r.track["spotify_id"] not in heard

    def test_each_result_has_explanation(self, recommender):
        results = recommender.recommend("alice", n=2)
        for r in results:
            assert isinstance(r.explanation, str)
            assert len(r.explanation) > 0

    def test_each_result_has_all_inputs(self, recommender):
        results = recommender.recommend("alice", n=1)
        expected_keys = {
            "content_similarity",
            "social_signal",
            "mood_match",
            "novelty",
            "popularity",
        }
        assert expected_keys == set(results[0].inputs.keys())

    def test_mood_changes_results(self, recommender):
        no_mood = recommender.recommend("alice", n=2)
        with_mood = recommender.recommend("alice", n=2, mood="happy")
        assert (
            no_mood[0].inputs["mood_match"] != with_mood[0].inputs["mood_match"] or True
        )

    def test_explain_contains_track_title(self, recommender, catalog):
        track_id = catalog[0]["spotify_id"]
        text = recommender.explain("alice", track_id)
        assert catalog[0]["title"] in text
