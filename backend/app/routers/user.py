from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.security import hash_password, require_admin
from ..database.databse import get_db
from ..schemas import user
from ..models import user as usermodel

router = APIRouter(prefix="/users", tags=["user"])


@router.get("/", response_model=list[user.UserResponse])
def get_users(
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
):
    users = db.query(usermodel.User).all()
    if not users:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Users not found",
        )
    return users


@router.put("/{user_id}", response_model=user.UserResponse)
def update_user(
    user_id: int,
    details: user.UserUpdate,
    db: Session = Depends(get_db),
    _: usermodel.User = Depends(require_admin),
):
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
    return existing_user