import os
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from app.auth_utils import get_session_user
from app import crud
from app.database import get_db
from app.models import Rating, Track, User
from app.routers import auth, recommend, social, user

app = FastAPI(title="Fuzzy Music Network")

app.add_middleware(SessionMiddleware, secret_key=os.environ.get("SESSION_SECRET", "dev-secret-change-before-deploy"))

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

app.include_router(auth.router)
app.include_router(recommend.router)
app.include_router(social.router)
app.include_router(user.router)


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    username = get_session_user(request)
    current_user = crud.get_user_by_username(db, username) if username else None
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"current_user": current_user},
    )


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    return {
        "tracks": db.scalar(select(func.count()).select_from(Track)),
        "users": db.scalar(select(func.count()).select_from(User)),
        "ratings": db.scalar(select(func.count()).select_from(Rating)),
    }


@app.get("/api/tracks")
def list_tracks(
    limit: int = 20, genre: str | None = None, db: Session = Depends(get_db)
):
    stmt = select(Track).limit(min(limit, 100))
    if genre:
        stmt = stmt.where(Track.genre == genre)
    return [
        {
            "id": t.id,
            "title": t.title,
            "artist": t.artist,
            "genre": t.genre,
            "popularity": t.popularity,
        }
        for t in db.scalars(stmt)
    ]


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    username = get_session_user(request)
    current_user = crud.get_user_by_username(db, username) if username else None
    rating_count = crud.count_user_ratings(db, current_user.id) if current_user else 0
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "current_user": current_user,
            "rating_count": rating_count,
            "level": crud.experience_level(rating_count),
        },
    )
