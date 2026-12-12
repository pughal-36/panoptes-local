from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.models import UserAccount
from app.db.session import get_db
from app.schemas.auth import AuthUserOut, LoginRequest, RegisterRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_user_out(user: UserAccount) -> AuthUserOut:
    role = "INSPECTOR" if user.role == "INSPECTOR" else "CITIZEN"
    return AuthUserOut(
        id=int(user.id),
        username=user.username,
        display_name=user.display_name,
        role=role,
        state=user.state,
        district=user.district,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_citizen(payload: RegisterRequest, db: Session = Depends(get_db)):
    username = payload.username.strip().lower()
    if len(username) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username must be at least 3 characters.",
        )

    existing = db.query(UserAccount).filter(UserAccount.username == username).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that username already exists.",
        )

    # Server-enforced role: public registration always assigns CITIZEN.
    user = UserAccount(
        username=username,
        display_name=(payload.display_name.strip() or username)[:120],
        password_hash=hash_password(payload.password),
        role="CITIZEN",
        state=payload.state.strip() or "Delhi",
        district=payload.district.strip() or "New Delhi",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=_to_user_out(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    username = payload.username.strip().lower()
    user = db.query(UserAccount).filter(UserAccount.username == username).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=_to_user_out(user))


@router.get("/me", response_model=AuthUserOut)
def get_me(current_user: UserAccount = Depends(get_current_user)):
    return _to_user_out(current_user)
