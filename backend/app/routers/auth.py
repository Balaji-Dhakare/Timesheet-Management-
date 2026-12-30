from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from ..database.databse import get_db
from ..models.user import Role, User
from ..schemas import user as userschema

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/signup",
    response_model=userschema.UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(
    details: userschema.SignupRequest,
    db: Session = Depends(get_db),
) -> User:
    user_role = db.query(Role).filter(Role.name == "user").first()
    if user_role is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The user role is not configured.",
        )

    new_user = User(
        email=details.email,
        password_hash=hash_password(details.password),
        role_id=user_role.id,
        user_code=details.user_code,
        first_name=details.first_name,
        last_name=details.last_name,
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or user code is already registered.",
        )
    db.refresh(new_user)
    return new_user


@router.post("/login", response_model=userschema.TokenResponse)
def login(
    details: userschema.LoginRequest,
    db: Session = Depends(get_db),
) -> userschema.TokenResponse:
    account = db.query(User).filter(User.email == details.email).first()
    if (
        account is None
        or account.account_status.lower() != "active"
        or not verify_password(details.password, account.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    account.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return userschema.TokenResponse(access_token=create_access_token(account.id))


@router.get("/me", response_model=userschema.UserResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
) -> User:
    return current_user
