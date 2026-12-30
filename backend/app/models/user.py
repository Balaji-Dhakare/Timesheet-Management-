from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    event,
    func,
    inspect,
    select,
)
from sqlalchemy.orm import Session, attributes, relationship

from ..database.databse import Base


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)


class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True, index=True)
    email = Column(String(150), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    reporting_manager_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    user_code = Column(String(30), nullable=False, unique=True)
    first_name = Column(String(100), nullable=False)
    middle_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=True)
    gender = Column(String(20), nullable=True)
    dob = Column(Date, nullable=True)
    department = Column(String(100), nullable=True)
    designation = Column(String(100), nullable=True)
    joining_date = Column(Date, nullable=True)
    address = Column(Text, nullable=True)
    account_status = Column(String(30), nullable=False, default="active")
    is_verified = Column(Boolean, nullable=False, default=False)
    last_login = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    reporting_manager = relationship(
        "User",
        remote_side=[id],
        back_populates="direct_reports",
    )
    direct_reports = relationship(
        "User",
        back_populates="reporting_manager",
    )


def _reporting_manager(session, user):
    state = inspect(user)
    manager_state = state.attrs.reporting_manager
    manager_id = user.reporting_manager_id

    if manager_id is not None and user.id == manager_id:
        return user

    if state.attrs.reporting_manager_id.history.has_changes():
        return session.get(User, manager_id) if manager_id is not None else None

    if manager_state.history.has_changes():
        return manager_state.value

    if manager_id is None:
        return None

    loaded_manager = manager_state.loaded_value
    if loaded_manager is not attributes.NO_VALUE and loaded_manager.id == manager_id:
        return loaded_manager

    return session.get(User, manager_id)


def _is_active(user):
    status = user.account_status
    if status is None and not inspect(user).attrs.account_status.history.has_changes():
        status = "active"
    return (status or "").strip().lower() == "active"


@event.listens_for(Session, "before_flush")
def validate_reporting_hierarchy(session, flush_context, instances):
    changed_users = {
        obj
        for obj in session.new.union(session.dirty)
        if isinstance(obj, User)
    }

    for user in changed_users:
        seen = set()
        current = user
        while current is not None:
            identity = (
                ("id", current.id)
                if current.id is not None
                else ("object", id(current))
            )
            if identity in seen:
                raise ValueError(
                    "Reporting-manager relationships cannot contain cycles."
                )
            seen.add(identity)

            manager = _reporting_manager(session, current)
            if manager is not None and not _is_active(manager):
                raise ValueError("A reporting manager must be active.")
            current = manager

        state = inspect(user)
        if (
            user.id is not None 
            and state.attrs.account_status.history.has_changes()
            and not _is_active(user)
        ):
            reports = session.execute(
                select(User).where(User.reporting_manager_id == user.id)
            ).scalars()
            for report in reports:
                if _reporting_manager(session, report) is user:
                    raise ValueError(
                        "A user with direct reports cannot be made inactive."
                    )
