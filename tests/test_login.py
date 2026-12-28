import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

import auth

GOOD = {"is_logged_in": True, "email": "a.person@sedemac.com",
        "email_verified": True, "hd": "sedemac.com", "name": "A Person"}


def run(user, configured=True):
    with patch.object(auth, "current_user", return_value=user), \
         patch.object(auth, "auth_configured", return_value=configured):
        return AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()


class LoginTests(unittest.TestCase):
    def assert_blocked(self, at):
        self.assertFalse(at.exception)
        self.assertEqual([t.value for t in at.title], ["SEDEMAC Login"])

    def test_company_user_gets_in(self):
        at = run(GOOD)
        self.assertFalse(at.exception)
        self.assertEqual(at.title[0].value, "Welcome, A Person")

    def test_signed_out_sees_login(self):
        at = run({"is_logged_in": False})
        self.assert_blocked(at)
        self.assertEqual(at.button[0].label, "Sign in with Google")

    def test_others_are_blocked(self):
        for change in ({"email": "x@gmail.com", "hd": None},
                       {"email": "x@notsedemac.com"},
                       {"email": "x@sedemac.com.evil.com"},
                       {"email_verified": False}, {"hd": None}, {"email": None}):
            with self.subTest(change):
                self.assert_blocked(run({**GOOD, **change}))

    def test_unconfigured(self):
        at = run({}, configured=False)
        self.assert_blocked(at)
        self.assertEqual(len(at.warning), 1)


if __name__ == "__main__":
    unittest.main()
