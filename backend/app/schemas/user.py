from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class UserBase(BaseModel):
    email: str
    role_id: int
    reporting_manager_id: Optional[int] = None
    user_code: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    phone: Optional[str] = None
    gender: Optional[str] = None
    dob: Optional[date] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    joining_date: Optional[date] = None
    address: Optional[str] = None
    account_status: str = "active"
    is_verified: bool = False


class UserCreate(UserBase):
    password: str


class UserUpdate(BaseModel):
    email: Optional[str] = None
    password: Optional[str] = None
    role_id: Optional[int] = None
    reporting_manager_id: Optional[int] = None
    user_code: Optional[str] = None
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    gender: Optional[str] = None
    dob: Optional[date] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    joining_date: Optional[date] = None
    address: Optional[str] = None
    account_status: Optional[str] = None
    is_verified: Optional[bool] = None


class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    last_login: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class UserInDB(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    password_hash: str
    last_login: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


User = UserResponse