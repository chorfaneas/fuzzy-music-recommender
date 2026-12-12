from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app import crud
from app.auth_utils import get_session_user
from app.database import get_db
from app.models import Like, Post, Track

router = APIRouter(tags=["social"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/feed", response_class=HTMLResponse)
def feed_page(request: Request, db: Session = Depends(get_db)):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    user = crud.get_user_by_username(db, username)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    posts = crud.get_feed_posts(db, user.id)
    liked_ids = {
        like.post_id for like in db.query(Like).filter(Like.user_id == user.id).all()
    }
    suggested = crud.get_suggested_users(db, user.id)
    rating_count = crud.count_user_ratings(db, user.id)
    following_count = crud.count_following(db, user.id)

    return templates.TemplateResponse(
        request=request,
        name="feed.html",
        context={
            "current_user": user,
            "user": user,
            "posts": posts,
            "suggested_users": suggested,
            "rating_count": rating_count,
            "following_count": following_count,
            "level": crud.experience_level(rating_count),
        },
    )


@router.post("/api/posts")
def create_post(
    request: Request,
    content: str = Form(...),
    track_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    username = get_session_user(request)
    if not username:
        raise HTTPException(status_code=401, detail="Not logged in")

    if not content.strip():
        raise HTTPException(status_code=422, detail="Post cannot be empty")

    user = crud.get_user_by_username(db, username)
    post = crud.create_post(db, user.id, content.strip(), track_id)

    track = db.get(Track, post.track_id) if post.track_id else None

    return {
        "id": post.id,
        "username": user.username,
        "display_name": user.display_name or user.username,
        "content": post.content,
        "track": {
            "title": track.title,
            "artist": track.artist,
            "genre": track.genre,
        }
        if track
        else None,
        "like_count": 0,
        "liked_by_me": False,
    }


@router.post("/api/posts/{post_id}/like")
def toggle_like(post_id: int, request: Request, db: Session = Depends(get_db)):
    username = get_session_user(request)
    if not username:
        raise HTTPException(status_code=401, detail="Not logged in")

    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    user = crud.get_user_by_username(db, username)
    is_liked, count = crud.toggle_like(db, user.id, post_id)
    return {"liked": is_liked, "count": count}


@router.post("/api/users/{target_username}/follow")
def toggle_follow(
    target_username: str, request: Request, db: Session = Depends(get_db)
):
    username = get_session_user(request)
    if not username:
        raise HTTPException(status_code=401, detail="Not logged in")
    if username == target_username:
        raise HTTPException(status_code=422, detail="Cannot follow yourself")

    current = crud.get_user_by_username(db, username)
    target = crud.get_user_by_username(db, target_username)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    is_following = crud.toggle_follow(db, current.id, target.id)
    return {"following": is_following, "username": target_username}


@router.get("/api/tracks/search")
def search_tracks(q: str = "", db: Session = Depends(get_db)):
    if len(q) < 2:
        return []
    return [
        {"id": t.id, "title": t.title, "artist": t.artist, "genre": t.genre}
        for t in crud.search_tracks(db, q)
    ]
