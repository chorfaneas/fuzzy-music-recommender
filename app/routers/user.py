from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import crud
from app.auth_utils import get_session_user
from app.database import get_db
from app.routers.recommend import VALID_MOODS

router = APIRouter(tags=["user"])
templates = Jinja2Templates(directory="app/templates")


class RatingIn(BaseModel):
    spotify_id: str
    score: float = Field(ge=1.0, le=5.0)


class PreferencesIn(BaseModel):
    exploration: float = Field(0.5, ge=0.0, le=1.0)
    mood: str | None = None


def _require_user_api(request: Request, db: Session):
    username = get_session_user(request)
    user = crud.get_user_by_username(db, username) if username else None
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user


@router.post("/api/ratings")
def rate_track(body: RatingIn, request: Request, db: Session = Depends(get_db)):
    user = _require_user_api(request, db)
    track = crud.get_track_by_spotify_id(db, body.spotify_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")

    crud.upsert_rating(db, user, track, body.score)
    return {"saved": True, "rating_count": crud.count_user_ratings(db, user.id)}


@router.post("/api/users/me/preferences")
def save_preferences(
    body: PreferencesIn, request: Request, db: Session = Depends(get_db)
):
    user = _require_user_api(request, db)
    if body.mood and body.mood not in VALID_MOODS:
        raise HTTPException(
            status_code=422, detail=f"Unknown mood. Valid: {sorted(VALID_MOODS)}"
        )
    crud.update_preferences(db, user, body.exploration, body.mood)
    return {"saved": True, "exploration": user.exploration, "mood": user.current_mood}


@router.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, db: Session = Depends(get_db)):
    username = get_session_user(request)
    user = crud.get_user_by_username(db, username) if username else None
    if not user:
        return RedirectResponse("/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "request": request,
            "current_user": user,
            "data": crud.get_profile_data(db, user),
            "moods": sorted(VALID_MOODS),
        },
    )


@router.get("/onboarding", response_class=HTMLResponse)
def onboarding_page(request: Request, db: Session = Depends(get_db)):
    username = get_session_user(request)
    user = crud.get_user_by_username(db, username) if username else None
    if not user:
        return RedirectResponse("/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="onboarding.html",
        context={
            "request": request,
            "current_user": user,
            "tracks": crud.get_onboarding_tracks(db, user.id),
            "rating_count": crud.count_user_ratings(db, user.id),
        },
    )
