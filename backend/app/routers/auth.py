from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.email import EmailDeliveryError, send_user_email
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
async def signup(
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
    try:
        await send_user_email(
            new_user.email,
            "Your account has been created",
            (
                f"Hello {new_user.first_name},\n\n"
                "Your Timesheet Management account has been created. "
                f"Your user code is {new_user.user_code}."
            ),
        )
    except EmailDeliveryError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The account was created, but its notification email could not be delivered.",
        ) from error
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


@router.put("/me", response_model=userschema.UserResponse)
async def update_profile(
    details: userschema.ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    update_data = details.model_dump(exclude_unset=True)
    password = update_data.pop("password", None)
    if password is not None:
        update_data["password_hash"] = hash_password(password)

    for field, value in update_data.items():
        setattr(current_user, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        )
    db.refresh(current_user)

    if update_data:
        try:
            await send_user_email(
                current_user.email,
                "Your account has been updated",
                f"Hello {current_user.first_name},\n\nYour account profile was updated.",
            )
        except EmailDeliveryError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Your profile was saved, but its notification email could not be delivered.",
            ) from error
    return current_user
