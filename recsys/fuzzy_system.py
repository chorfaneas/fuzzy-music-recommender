from fuzzy.engine import LinguisticVariable, MamdaniEngine, Rule
from fuzzy.membership import FuzzySet


def _three_level(name: str, low: str, mid: str, high: str) -> LinguisticVariable:
    var = LinguisticVariable(name, 0.0, 1.0)
    var.add(FuzzySet(low, "trapmf", [0.0, 0.0, 0.15, 0.40]))
    var.add(FuzzySet(mid, "trimf", [0.25, 0.50, 0.75]))
    var.add(FuzzySet(high, "trapmf", [0.60, 0.85, 1.0, 1.0]))
    return var


def build_input_variables() -> list[LinguisticVariable]:
    content = _three_level("content_similarity", "Low", "Medium", "High")
    social = _three_level("social_signal", "Weak", "Medium", "Strong")
    mood = _three_level("mood_match", "Poor", "Acceptable", "Ideal")

    novelty = LinguisticVariable("novelty", 0.0, 1.0)
    novelty.add(FuzzySet("Familiar", "trapmf", [0.0, 0.0, 0.15, 0.35]))
    novelty.add(FuzzySet("Balanced", "trimf", [0.25, 0.50, 0.75]))
    novelty.add(FuzzySet("Adventurous", "trapmf", [0.65, 0.85, 1.0, 1.0]))

    popularity = LinguisticVariable("popularity", 0.0, 100.0)
    popularity.add(FuzzySet("Niche", "trapmf", [0.0, 0.0, 15.0, 40.0]))
    popularity.add(FuzzySet("Medium", "trimf", [25.0, 50.0, 75.0]))
    popularity.add(FuzzySet("Mainstream", "trapmf", [60.0, 85.0, 100.0, 100.0]))

    return [content, social, mood, novelty, popularity]


def build_output_variable() -> LinguisticVariable:
    out = LinguisticVariable("recommendation", 0.0, 100.0)
    out.add(FuzzySet("Reject", "trapmf", [0.0, 0.0, 8.0, 22.0]))
    out.add(FuzzySet("Low", "trimf", [12.0, 30.0, 48.0]))
    out.add(FuzzySet("Medium", "trimf", [35.0, 50.0, 65.0]))
    out.add(FuzzySet("High", "trimf", [52.0, 70.0, 88.0]))
    out.add(FuzzySet("VeryHigh", "trapmf", [78.0, 92.0, 100.0, 100.0]))
    return out


def build_rule_base() -> list[Rule]:
    R = Rule
    return [
        R(
            [("content_similarity", "High"), ("social_signal", "Strong")],
            "VeryHigh",
            label="matches your taste and liked by similar users",
        ),
        R(
            [("content_similarity", "High"), ("social_signal", "Medium")],
            "High",
            label="matches your listening profile",
        ),
        R(
            [("content_similarity", "High"), ("social_signal", "Weak")],
            "Medium",
            label="fits your profile but few similar users rated it",
        ),
        R(
            [("content_similarity", "Medium"), ("social_signal", "Strong")],
            "High",
            label="popular among users with similar taste",
        ),
        R(
            [("content_similarity", "Medium"), ("social_signal", "Medium")],
            "Medium",
            label="moderate match with your profile",
        ),
        R(
            [("content_similarity", "Medium"), ("social_signal", "Weak")],
            "Low",
            label="limited match and weak social signal",
        ),
        R(
            [("content_similarity", "Low"), ("social_signal", "Strong")],
            "Medium",
            label="differs from your usual but liked by similar users",
        ),
        R(
            [("content_similarity", "Low"), ("social_signal", "Medium")],
            "Low",
            label="low match with your listening history",
        ),
        R(
            [("content_similarity", "Low"), ("social_signal", "Weak")],
            "Reject",
            label="does not fit your profile",
        ),
        R(
            [("mood_match", "Ideal"), ("content_similarity", "High")],
            "VeryHigh",
            label="perfect match for your current mood",
        ),
        R(
            [("mood_match", "Ideal"), ("content_similarity", "Medium")],
            "High",
            label="fits your declared mood",
        ),
        R(
            [("mood_match", "Ideal"), ("social_signal", "Strong")],
            "VeryHigh",
            label="fits your mood and popular in your neighbourhood",
        ),
        R(
            [("mood_match", "Poor"), ("content_similarity", "High")],
            "Medium",
            label="fits your taste but not your current mood",
        ),
        R(
            [("mood_match", "Poor"), ("content_similarity", "Medium")],
            "Low",
            label="does not match your current mood",
        ),
        R(
            [("mood_match", "Poor"), ("content_similarity", "Low")],
            "Reject",
            label="wrong mood and low profile match",
        ),
        R(
            [("novelty", "Balanced"), ("content_similarity", "High")],
            "VeryHigh",
            label="familiar enough, fresh enough",
        ),
        R(
            [("novelty", "Balanced"), ("social_signal", "Strong")],
            "High",
            label="fresh pick liked by similar users",
        ),
        R(
            [
                ("novelty", "Familiar"),
                ("content_similarity", "High"),
                ("popularity", "Mainstream"),
            ],
            "Medium",
            label="very similar to what you already listen to",
        ),
        R(
            [("novelty", "Familiar"), ("social_signal", "Weak")],
            "Low",
            label="repetitive with no social support",
        ),
        R(
            [
                ("novelty", "Adventurous"),
                ("social_signal", "Strong"),
                ("mood_match", "Ideal"),
            ],
            "High",
            label="bold pick with strong signals it will suit you",
        ),
        R(
            [("novelty", "Adventurous"), ("social_signal", "Weak")],
            "Reject",
            label="too far from your profile with no social backing",
        ),
        R(
            [("novelty", "Adventurous"), ("content_similarity", "Low")],
            "Low",
            label="high risk for your taste",
        ),
        R(
            [("popularity", "Mainstream"), ("content_similarity", "Medium")],
            "Medium",
            weight=0.6,
            label="popular track with acceptable match",
        ),
        R(
            [
                ("popularity", "Niche"),
                ("content_similarity", "High"),
                ("novelty", "Balanced"),
            ],
            "High",
            weight=0.8,
            label="hidden gem that fits your profile",
        ),
        R(
            [
                ("popularity", "Niche"),
                ("social_signal", "Weak"),
                ("content_similarity", "Low"),
            ],
            "Reject",
            label="unknown track with no evidence of fit",
        ),
        R(
            [("popularity", "Medium"), ("mood_match", "Ideal")],
            "High",
            weight=0.7,
            label="fits your mood well",
        ),
        R(
            [
                ("content_similarity", "High"),
                ("mood_match", "Ideal"),
                ("novelty", "Balanced"),
            ],
            "VeryHigh",
            label="ideal combination of taste, mood and freshness",
        ),
        R(
            [
                ("content_similarity", "Medium"),
                ("mood_match", "Acceptable"),
                ("social_signal", "Medium"),
            ],
            "Medium",
            label="solid choice across all criteria",
        ),
        R(
            [
                ("content_similarity", "Low"),
                ("mood_match", "Poor"),
                ("novelty", "Adventurous"),
            ],
            "Reject",
            label="diverges on every criterion",
        ),
        R(
            [
                ("social_signal", "Strong"),
                ("popularity", "Niche"),
                ("novelty", "Balanced"),
            ],
            "VeryHigh",
            label="hidden gem from your music neighbourhood",
        ),
        R(
            [
                ("mood_match", "Acceptable"),
                ("content_similarity", "High"),
                ("social_signal", "Medium"),
            ],
            "High",
            label="reliable pick for your profile",
        ),
        R(
            [
                ("novelty", "Familiar"),
                ("mood_match", "Ideal"),
                ("content_similarity", "High"),
            ],
            "High",
            label="safe choice that perfectly fits your mood",
        ),
    ]


def build_engine() -> MamdaniEngine:
    return MamdaniEngine(
        inputs=build_input_variables(),
        output=build_output_variable(),
        rules=build_rule_base(),
    )
