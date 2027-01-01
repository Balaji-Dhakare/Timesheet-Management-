import os
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault("DATABASE_HOST", "localhost")
os.environ.setdefault("DATABASE_NAME", "test")
os.environ.setdefault("DATABASE_PORT", "3306")
os.environ.setdefault("DATABASE_USER", "test")
os.environ.setdefault("DATABASE_PASSWORD", "test")
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-at-least-32-bytes"

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.email import send_user_email
from app.core.security import verify_password
from app.database.databse import Base
from app.models.user import Role, User
from app.routers.auth import update_profile
from app.routers.user import create_user, delete_user, get_users, update_user_status
from app.schemas.user import (
    AccountStatusUpdate,
    ProfileUpdate,
    UserCreate,
)


class UserManagementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

        @event.listens_for(self.db, "before_flush")
        def assign_sqlite_user_ids(session, flush_context, instances):
            for new_user in session.new:
                if isinstance(new_user, User) and new_user.id is None:
                    largest_id = session.connection().execute(
                        select(func.max(User.id))
                    ).scalar_one()
                    new_user.id = (largest_id or 0) + 1

        self.admin_role = Role(id=1, name="admin")
        self.employee_role = Role(id=2, name="user")
        self.admin = User(
            id=10,
            email="admin@example.com",
            password_hash="unused",
            role_id=self.admin_role.id,
            user_code="ADM001",
            first_name="Admin",
            last_name="User",
        )
        self.db.add_all([self.admin_role, self.employee_role, self.admin])
        self.db.commit()

    async def asyncTearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    async def test_admin_creation_hashes_password_and_sends_notification(self) -> None:
        details = UserCreate(
            email="Employee@Example.com",
            password="a-long-test-password",
            role_id=self.employee_role.id,
            user_code="USR001",
            first_name="Employee",
            last_name="One",
        )

        with patch(
            "app.routers.user.send_user_email",
            new_callable=AsyncMock,
        ) as send:
            created = await create_user(details, self.db, self.admin)

        self.assertEqual(created.email, "employee@example.com")
        self.assertTrue(
            verify_password("a-long-test-password", created.password_hash)
        )
        send.assert_awaited_once()
        self.assertEqual(send.await_args.args[0], "employee@example.com")

    async def test_email_sender_uses_fastapi_mail(self) -> None:
        with patch(
            "app.core.email.fast_mail.send_message",
            new_callable=AsyncMock,
        ) as send:
            await send_user_email(
                "employee@example.com",
                "Account updated",
                "Your account was updated.",
            )

        message = send.await_args.args[0]
        self.assertEqual(message.subject, "Account updated")
        self.assertEqual(message.recipients[0].email, "employee@example.com")

    async def test_listing_filters_users_and_returns_empty_list(self) -> None:
        self.db.add_all(
            [
                User(
                    id=11,
                    email="alice@example.com",
                    password_hash="unused",
                    role_id=self.employee_role.id,
                    user_code="USR001",
                    first_name="Alice",
                    last_name="Jones",
                    department="Engineering",
                ),
                User(
                    id=12,
                    email="bob@example.com",
                    password_hash="unused",
                    role_id=self.employee_role.id,
                    user_code="USR002",
                    first_name="Bob",
                    last_name="Smith",
                    department="Finance",
                ),
            ]
        )
        self.db.commit()

        filtered = get_users(
            search="ALICE",
            account_status="active",
            role_id=self.employee_role.id,
            department="Engineering",
            offset=0,
            limit=100,
            db=self.db,
            _=self.admin,
        )
        empty = get_users(
            search="nobody",
            offset=0,
            limit=100,
            db=self.db,
            _=self.admin,
        )

        self.assertEqual(
            [employee.email for employee in filtered],
            ["alice@example.com"],
        )
        self.assertEqual(empty, [])

    async def test_status_change_sends_notification(self) -> None:
        employee = User(
            id=11,
            email="employee@example.com",
            password_hash="unused",
            role_id=self.employee_role.id,
            user_code="USR001",
            first_name="Employee",
            last_name="One",
        )
        self.db.add(employee)
        self.db.commit()

        with patch(
            "app.routers.user.send_user_email",
            new_callable=AsyncMock,
        ) as send:
            updated = await update_user_status(
                employee.id,
                AccountStatusUpdate(account_status="inactive"),
                self.db,
                self.admin,
            )

        self.assertEqual(updated.account_status, "inactive")
        send.assert_awaited_once()

    async def test_admin_can_delete_user_without_direct_reports(self) -> None:
        employee = User(
            id=11,
            email="employee@example.com",
            password_hash="unused",
            role_id=self.employee_role.id,
            user_code="USR001",
            first_name="Employee",
            last_name="One",
        )
        self.db.add(employee)
        self.db.commit()

        response = delete_user(employee.id, self.db, self.admin)

        self.assertEqual(response.status_code, 204)
        self.assertIsNone(self.db.get(User, employee.id))

    async def test_profile_update_cannot_change_role_or_status(self) -> None:
        details = ProfileUpdate.model_validate(
            {
                "first_name": "Updated",
                "role_id": self.admin_role.id,
                "account_status": "inactive",
            }
        )

        with patch("app.routers.auth.send_user_email", new_callable=AsyncMock):
            updated = await update_profile(details, self.admin, self.db)

        self.assertEqual(updated.first_name, "Updated")
        self.assertEqual(updated.role_id, self.admin_role.id)
        self.assertEqual(updated.account_status, "active")


if __name__ == "__main__":
    unittest.main()
