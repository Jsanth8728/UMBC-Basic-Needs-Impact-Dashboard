"""Login must work with both fresh and migrated account column orders."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
import jwt
import login


class LoginColumnOrderTests(unittest.TestCase):
    def make_database(self, password_last=False, **overrides):
        account = {
            "student_id": "A001", "first_name": "Test", "last_name": "Admin",
            "email": "admin@example.com", "passwords": "test-password",
            "acc_role": "admin", "department": None, "ethnicity": None,
            "age": None, "student_level": None, "is_international": False,
            "is_first_generation": False, "created_at": datetime.now(timezone.utc),
            "approved": "approved",
            "expire_date": datetime.now(timezone.utc) + timedelta(days=1),
        }
        account.update(overrides)
        if password_last:
            account["passwords"] = account.pop("passwords")
        db = Mock()
        db.cursor.description = [SimpleNamespace(name=name) for name in account]
        db.getData.side_effect = lambda table, column, value: [tuple(account.values())] if account.get(column) == value else []
        return db

    def test_approved_account_logs_in_with_either_column_order(self):
        for password_last in (False, True):
            with self.subTest(password_last=password_last):
                db = self.make_database(password_last)
                secret = "test-secret-for-column-order-regression-only"
                with patch.object(login, "DBManager", return_value=db), patch.object(login, "JWT_SECRET_KEY", secret):
                    result = login.login(login.LoginRequest(user_id="A001", password="test-password"))
                self.assertEqual(result.user_id, "A001")
                self.assertEqual(result.role, "admin")
                payload = jwt.decode(result.access_token, secret, algorithms=["HS256"])
                self.assertEqual(payload["sub"], "A001")
                self.assertEqual(payload["role"], "admin")
                self.assertEqual(db.getData.call_args.args, ("account", "student_id", "A001"))
                db.close.assert_called_once()

    def test_rejections_are_preserved_with_either_column_order(self):
        cases = [
            ({"approved": "pending"}, "test-password", 403, "Account has not been approved."),
            ({"expire_date": datetime.now(timezone.utc) - timedelta(days=1)}, "test-password", 403, "Account has expired."),
            ({}, "wrong-password", 401, "Invalid username or password."),
        ]
        for password_last in (False, True):
            for overrides, password, status, detail in cases:
                with self.subTest(password_last=password_last, detail=detail):
                    db = self.make_database(password_last, **overrides)
                    with patch.object(login, "DBManager", return_value=db), patch.object(login, "JWT_SECRET_KEY", "test-secret"):
                        with self.assertRaises(HTTPException) as caught:
                            login.login(login.LoginRequest(user_id="A001", password=password))
                    self.assertEqual(caught.exception.status_code, status)
                    self.assertEqual(caught.exception.detail, detail)
                    db.close.assert_called_once()

    def test_file_authentication_uses_current_account_fields(self):
        secret = "test-secret-for-column-order-regression-only"
        token = jwt.encode({"sub": "A001", "role": "admin"}, secret, algorithm="HS256")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        for password_last in (False, True):
            db = self.make_database(password_last, acc_role="staff")
            with patch.object(login, "DBManager", return_value=db), patch.object(login, "JWT_SECRET_KEY", secret):
                self.assertEqual(login.get_current_user(credentials)["role"], "staff")
            db = self.make_database(password_last, approved="rejected")
            with patch.object(login, "DBManager", return_value=db), patch.object(login, "JWT_SECRET_KEY", secret):
                with self.assertRaises(HTTPException) as caught:
                    login.get_current_user(credentials)
                self.assertEqual(caught.exception.status_code, 403)

    def test_legacy_database_accepts_campus_id_and_email_without_username_query(self):
        for identifier in ("A001", "admin@example.com", "unknown-user"):
            db = self.make_database()
            with patch.object(login, "DBManager", return_value=db), patch.object(login, "JWT_SECRET_KEY", "test-secret-for-login-regression-only"):
                if identifier == "unknown-user":
                    with self.assertRaises(HTTPException) as caught:
                        login.login(login.LoginRequest(user_id=identifier, password="test-password"))
                    self.assertEqual(caught.exception.status_code, 401)
                else:
                    result = login.login(login.LoginRequest(user_id=identifier, password="test-password"))
                    self.assertEqual(result.user_id, "A001")
            self.assertNotIn("username", [call.args[1] for call in db.getData.call_args_list])

    def test_username_login_when_database_has_username_column(self):
        db = self.make_database(username="test_admin")
        with patch.object(login, "DBManager", return_value=db), patch.object(login, "JWT_SECRET_KEY", "test-secret-for-login-regression-only"):
            result = login.login(login.LoginRequest(user_id="test_admin", password="test-password"))
        self.assertEqual(result.user_id, "A001")
        self.assertEqual(db.getData.call_args.args, ("account", "username", "test_admin"))


if __name__ == "__main__":
    unittest.main()
