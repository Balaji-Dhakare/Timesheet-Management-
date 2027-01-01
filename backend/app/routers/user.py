from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.email import EmailDeliveryError, send_user_email
from ..core.security import hash_password, require_admin
from ..database.databse import get_db
from ..models import user as usermodel
from ..schemas import user

router = APIRouter(prefix="/users", tags=["user"])


def _email_failure() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="The user change was saved, but its notification email could not be delivered.",
    )


@router.post(
    "/",
    response_model=user.UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    details: user.UserCreate,
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
) -> usermodel.User:
    if db.get(usermodel.Role, details.role_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The selected role does not exist.",
        )

    new_user = usermodel.User(
        **details.model_dump(exclude={"password"}),
        password_hash=hash_password(details.password),
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or user code is already registered, or the reporting manager is invalid.",
        )
    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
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
        raise _email_failure() from error
    return new_user


@router.get("/", response_model=list[user.UserResponse])
def get_users(
    search: Optional[str] = None,
    account_status: Optional[Literal["active", "inactive"]] = None,
    role_id: Optional[int] = None,
    department: Optional[str] = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
) -> list[usermodel.User]:
    query = db.query(usermodel.User)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                usermodel.User.first_name.ilike(pattern),
                usermodel.User.last_name.ilike(pattern),
                usermodel.User.email.ilike(pattern),
                usermodel.User.user_code.ilike(pattern),
            )
        )
    if account_status:
        query = query.filter(
            usermodel.User.account_status == account_status.strip().lower()
        )
    if role_id is not None:
        query = query.filter(usermodel.User.role_id == role_id)
    if department:
        query = query.filter(usermodel.User.department.ilike(department.strip()))

    return query.order_by(usermodel.User.id).offset(offset).limit(limit).all()


@router.get("/{user_id}", response_model=user.UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
) -> usermodel.User:
    existing_user = db.get(usermodel.User, user_id)
    if existing_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return existing_user


@router.put("/{user_id}", response_model=user.UserResponse)
async def update_user(
    user_id: int,
    details: user.UserUpdate,
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
) -> usermodel.User:
    existing_user = db.get(usermodel.User, user_id)
    if existing_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    update_data = details.model_dump(exclude_unset=True)
    password = update_data.pop("password", None)
    if password is not None:
        update_data["password_hash"] = hash_password(password)

    for field, value in update_data.items():
        setattr(existing_user, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email, user code, role, or reporting manager is invalid or already in use.",
        )
    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )

    db.refresh(existing_user)
    if update_data:
        try:
            await send_user_email(
                existing_user.email,
                "Your account has been updated",
                f"Hello {existing_user.first_name},\n\nYour account profile was updated.",
            )
        except EmailDeliveryError as error:
            raise _email_failure() from error
    return existing_user


@router.patch("/{user_id}/status", response_model=user.UserResponse)
async def update_user_status(
    user_id: int,
    details: user.AccountStatusUpdate,
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
) -> usermodel.User:
    existing_user = db.get(usermodel.User, user_id)
    if existing_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    existing_user.account_status = details.account_status
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The user status conflicts with existing reporting relationships.",
        )
    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )
    db.refresh(existing_user)

    try:
        await send_user_email(
            existing_user.email,
            "Your account status has been updated",
            (
                f"Hello {existing_user.first_name},\n\n"
                f"Your account is now {existing_user.account_status}."
            ),
        )
    except EmailDeliveryError as error:
        raise _email_failure() from error
    return existing_user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
) -> Response:
    existing_user = db.get(usermodel.User, user_id)
    if existing_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if (
        db.query(usermodel.User)
        .filter(usermodel.User.reporting_manager_id == user_id)
        .first()
        is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with direct reports cannot be deleted.",
        )

    db.delete(existing_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The user cannot be deleted while referenced by other records.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
