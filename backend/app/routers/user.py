from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session 
from ..database.databse import get_db
from ..schemas import user
from ..models import user as usermodel

router = APIRouter(prefix="/users", tags=["user"])


@router.get("/", response_model=list[user.UserResponse])
def get_users(db: Session = Depends(get_db)):
    users = db.query(usermodel.User).all()
    if not users:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Users not found",
        )
    return users