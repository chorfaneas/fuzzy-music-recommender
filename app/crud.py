from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session, selectinload
from app.models import Follow, Like, Post, Rating, Track, User


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def get_all_tracks(db: Session) -> list[Track]:
    return list(db.scalars(select(Track)))


def get_ratings_dict(db: Session) -> dict[int, dict[str, float]]:
    rows = db.execute(
        select(User.username, Track.spotify_id, Rating.score)
        .join(Rating, Rating.user_id == User.id)
        .join(Track, Rating.track_id == Track.id)
    ).all()

    result: dict[str, dict[str, float]] = {}
    for username, spotify_id, score in rows:
        result.setdefault(username, {})[spotify_id] = score

    return result


def get_track_by_spotify_id(db: Session, spotify_id: str) -> Track | None:
    return db.scalar(select(Track).where(Track.spotify_id == spotify_id))


def upsert_rating(
    db: Session, user: User | int, track: Track | int, score: float
) -> Rating:
    uid = user.id if hasattr(user, "id") else user
    tid = track.id if hasattr(track, "id") else track

    rating = db.scalar(
        select(Rating).where(Rating.user_id == uid, Rating.track_id == tid)
    )
    if rating:
        rating.score = float(score)
    else:
        rating = Rating(user_id=uid, track_id=tid, score=float(score))
        db.add(rating)

    db.commit()
    db.refresh(rating)
    return rating


def create_user(
    db: Session, username: str, display_name: str, password_hash: str
) -> User:
    user = User(
        username=username, display_name=display_name, password_hash=password_hash
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_post(
    db: Session, user_id: int, content: str, track_id: int | None = None
) -> Post:
    post = Post(user_id=user_id, content=content, track_id=track_id)
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


def get_feed_posts(db: Session, user_id: int, limit: int = 30) -> list[Post]:
    followed_ids = list(
        db.scalars(select(Follow.followed_id).where(Follow.follower_id == user_id))
    )
    author_ids = followed_ids + [user_id]

    return list(
        db.scalars(
            select(Post)
            .where(Post.user_id.in_(author_ids))
            .options(
                selectinload(Post.user),
                selectinload(Post.track),
                selectinload(Post.likes),
            )
            .order_by(Post.created_at.desc())
            .limit(limit)
        )
    )


def toggle_like(db: Session, user_id: int, post_id: int) -> tuple[bool, int]:
    existing = db.scalar(
        select(Like).where(Like.user_id == user_id, Like.post_id == post_id)
    )
    if existing:
        db.delete(existing)
        is_liked = False
    else:
        db.add(Like(user_id=user_id, post_id=post_id))
        is_liked = True
    db.commit()
    count = db.scalar(
        select(func.count()).select_from(Like).where(Like.post_id == post_id)
    )
    return is_liked, int(count)


def toggle_follow(db: Session, follower_id: int, followed_id: int) -> bool:
    existing = db.scalar(
        select(Follow).where(
            Follow.follower_id == follower_id,
            Follow.followed_id == followed_id,
        )
    )
    if existing:
        db.delete(existing)
        db.commit()
        return False
    db.add(Follow(follower_id=follower_id, followed_id=followed_id))
    db.commit()
    return True


def get_suggested_users(
    db: Session, current_user_id: int, limit: int = 5
) -> list[User]:
    already_followed = select(Follow.followed_id).where(
        Follow.follower_id == current_user_id
    )
    return list(
        db.scalars(
            select(User)
            .where(User.id != current_user_id)
            .where(User.id.not_in(already_followed))
            .order_by(func.random())
            .limit(limit)
        )
    )


def search_tracks(db: Session, q: str, limit: int = 8) -> list[Track]:
    return list(
        db.scalars(
            select(Track)
            .where(or_(Track.title.ilike(f"%{q}%"), Track.artist.ilike(f"%{q}%")))
            .limit(limit)
        )
    )


def count_user_ratings(db: Session, user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(Rating).where(Rating.user_id == user_id)
        )
        or 0
    )


def count_following(db: Session, user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Follow)
            .where(Follow.follower_id == user_id)
        )
        or 0
    )


def count_followers(db: Session, user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Follow)
            .where(Follow.followed_id == user_id)
        )
        or 0
    )


def experience_level(rating_count: int) -> str:
    if rating_count < 5:
        return "new"
    if rating_count > 20:
        return "expert"
    return "intermediate"


def update_preferences(
    db: Session, user: User, exploration: float, mood: str | None
) -> User:
    user.exploration = exploration
    user.current_mood = mood or None
    db.commit()
    db.refresh(user)
    return user


def get_profile_data(db: Session, user: User) -> dict:
    post_count = db.scalar(
        select(func.count()).select_from(Post).where(Post.user_id == user.id)
    )

    favourite_genres = db.execute(
        select(Track.genre, func.count().label("n"))
        .join(Rating, Rating.track_id == Track.id)
        .where(Rating.user_id == user.id, Rating.score >= 4.0)
        .group_by(Track.genre)
        .order_by(func.count().desc())
        .limit(5)
    ).all()

    recent_ratings = db.execute(
        select(Track.title, Track.artist, Rating.score)
        .join(Rating, Rating.track_id == Track.id)
        .where(Rating.user_id == user.id)
        .order_by(Rating.id.desc())
        .limit(10)
    ).all()

    return {
        "posts": int(post_count or 0),
        "following": count_following(db, user.id),
        "followers": count_followers(db, user.id),
        "ratings": count_user_ratings(db, user.id),
        "favourite_genres": [(g, int(n)) for g, n in favourite_genres],
        "recent_ratings": [(t, a, float(s)) for t, a, s in recent_ratings],
    }


def get_onboarding_tracks(db: Session, user_id: int, n: int = 10) -> list[Track]:

    already_rated = select(Rating.track_id).where(Rating.user_id == user_id)
    candidates = db.scalars(
        select(Track)
        .where(Track.id.not_in(already_rated))
        .order_by(Track.popularity.desc())
        .limit(400)
    )
    picked: list[Track] = []
    seen_genres: set[str] = set()
    for track in candidates:
        if track.genre in seen_genres:
            continue
        seen_genres.add(track.genre)
        picked.append(track)
        if len(picked) == n:
            break
    return picked
