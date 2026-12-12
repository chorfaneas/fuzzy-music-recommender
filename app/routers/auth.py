from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app import crud
from app.auth_utils import get_session_user, hash_password, verify_password
from app.database import get_db

router = APIRouter(tags=["auth"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html", context={})


@router.post("/login")
def login_post(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = crud.get_user_by_username(db, username)
    error = None
    if not user:
        error = "Username not found."
    elif not verify_password(password, user.password_hash):
        error = "Wrong password."

    if error:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"error": error},
            status_code=422,
        )

    request.session["username"] = user.username
    return RedirectResponse("/feed", status_code=303)


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request=request, name="register.html", context={})


@router.post("/register")
def register_post(
    request: Request,
    username: str = Form(...),
    display_name: str = Form(""),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    error = None
    if len(username) < 3:
        error = "Username must be at least 3 characters."
    elif not username.replace("_", "").isalnum():
        error = "Username can only contain letters, numbers and underscores."
    elif len(password) < 6:
        error = "Password must be at least 6 characters."
    elif crud.get_user_by_username(db, username):
        error = f"Username '{username}' is already taken."

    if error:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": error},
            status_code=422,
        )

    crud.create_user(db, username, display_name or username, hash_password(password))
    return RedirectResponse("/login?registered=1", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
