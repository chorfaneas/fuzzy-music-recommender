# Fuzzy Music Recommender & Social Network

Coursework for the MSc in *Advanced Informatics and Computing Systems – Software Development and Artificial Intelligence* (track: *Artificial Intelligence and Smart Software Applications*), Department of Informatics, University of Piraeus. Courses: **Fuzzy Software Systems Technology** and **User Experience in Artificial Intelligence**.

## Purpose
A music social network whose recommendations come from a Mamdani fuzzy inference system.

- `fuzzy/` – a small fuzzy-logic engine written from scratch: triangular and trapezoidal membership
  functions, linguistic variables, rules and a Mamdani inference engine.
- `recsys/` – recommendation features (content similarity, mood match, novelty, social signal),
  the rule base, and `FuzzyMusicRecommender`.
- `app/` – FastAPI web app with Jinja2 templates: register/login, onboarding, profile, ratings,
  a feed with posts, likes and follows, and recommendations with an explanation endpoint.
- `scripts/seed_db.py` – loads tracks from a CSV and creates demo users in SQLite.
- `scripts/run_fuzzy.py` – recommendations for one user from the command line.
- `scripts/evaluate.py` – offline evaluation against random and popularity baselines
  (results of the original run: `output/evaluation.csv`).
- `tests/` – unit tests for the fuzzy engine and the recommender.

## Technologies
Python, FastAPI, Starlette sessions, SQLAlchemy (SQLite), Jinja2, pandas, NumPy, pytest.

## Data
The track catalogue is a Spotify tracks dataset from Kaggle (columns include `track_id`, `artists`,
`track_name`, `popularity`, audio features and `track_genre`). Download it and save it as
`data/raw/dataset.csv`. The database `music.db` is created by the seed script.

## Installation
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

## Running
From the repository root:
```bash
python -m pytest tests
python -m scripts.seed_db --reset             # options: --csv, --tracks, --users
uvicorn app.main:app --reload                  # http://127.0.0.1:8000
python -m scripts.run_fuzzy --user demo000 --n 5
python -m scripts.evaluate
```
Set `SESSION_SECRET` (see `.env.example`) for anything beyond local use.
