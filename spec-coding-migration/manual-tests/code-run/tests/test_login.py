"""Executable acceptance checks for REQ-001 and TASK-001 (stdlib only).

Runs standalone: `python tests/test_login.py` exits 0 when all documented
acceptance cases hold, 1 otherwise.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from login import VALID_USERS, check_credentials, login  # noqa: E402


class LoginAcceptanceTests(unittest.TestCase):
    def assert_outcome(self, email, password, accepted):
        self.assertEqual(check_credentials(email, password), accepted)
        self.assertEqual(
            login(email, password),
            "session issued" if accepted else "login failed",
        )

    def test_registered_credentials(self):
        self.assert_outcome("alice@example.com", "wonderland-42", True)

    def test_wrong_password(self):
        self.assert_outcome("alice@example.com", "wrong-password", False)

    def test_unknown_user(self):
        self.assert_outcome("ghost@example.com", "wonderland-42", False)

    def test_password_length_boundaries(self):
        for password, accepted in [
            ("", False),
            ("x" * 11, False),
            ("x" * 12, True),
            ("x" * 13, True),
            ("\u00e9" * 11, False),
            ("\u00e9" * 12, True),
            ("\U0001f512" * 11, False),
            ("\U0001f512" * 12, True),
        ]:
            with self.subTest(password=password, length=len(password)):
                with patch.dict(VALID_USERS, {"alice@example.com": password}):
                    self.assert_outcome("alice@example.com", password, accepted)

    def test_local_part_containment(self):
        for email, password in [
            ("alice@example.com", "alice1234567"),
            ("alice@example.com", "123alice4567"),
            ("alice@example.com", "1234567alice"),
            ("alice@example.com", "alice" * 3),
            ("a@example.com", "12345678901a"),
            ("alice.smith@example.com", "alice.smith!"),
            ("alice+tag@example.com", "12alice+tag34"),
            ("abcdefghijkl@example.com", "abcdefghijkl"),
        ]:
            with self.subTest(email=email, password=password):
                with patch.dict(VALID_USERS, {email: password}):
                    self.assert_outcome(email, password, False)

    def test_literal_local_part_only(self):
        for email, password in [
            ("alice@example.com", "ALICE1234567"),
            ("Alice@example.com", "alice1234567"),
            ("alice@example.com", "alic12345678"),
            ("alice@example.com", "example.com!"),
            ("alice.smith@example.com", "aliceXsmith!"),
            ("alice+tag@example.com", "alice1234567"),
            ("abcdefghijklmn@example.com", "abcdefghijkl"),
        ]:
            with self.subTest(email=email, password=password):
                with patch.dict(VALID_USERS, {email: password}):
                    self.assert_outcome(email, password, True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
