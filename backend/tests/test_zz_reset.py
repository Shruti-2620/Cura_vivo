"""Runs last because it resets the test data."""
import sys

import seed


def test_signed_in_users_survive_a_demo_reset(who):
    assert who["meera"]("GET", "/auth/me").status_code == 200
    sys.argv = ["seed.py", "--reset"]
    seed.run()
    for name in ("meera", "kavya", "neil", "admin"):
        assert who[name]("GET", "/auth/me").status_code == 200, name
    assert who["meera"]("GET", "/records/me").json()["visits"]
