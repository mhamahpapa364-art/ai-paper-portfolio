import unittest
from unittest import mock

from src import manager

STATE = {"status": "live", "inception_date": "2026-09-24"}


def run_review(state, reply, **kw):
    seen = {}

    def fake_call(system, user, cfg, tools, warnings, max_tokens=None):
        seen["max_tokens"] = max_tokens
        return reply, 0.2, []

    warnings = []
    with mock.patch.object(manager, "call_claude", fake_call):
        out = manager.monthly_review(state, kw.get("cfg", {}), [], "2026-12-05", warnings)
    return out, warnings, seen


class MonthlyRetryTest(unittest.TestCase):
    def test_failed_review_is_retried_not_marked_done(self):
        st = dict(STATE)
        self.assertTrue(manager.monthly_due(st, "2026-12-05"))
        out, warnings, _ = run_review(st, '{"lessons_md": "cut off mid-')   # truncated JSON
        self.assertEqual(out, {"cost": 0.2})
        self.assertNotIn("last_monthly_review", st)
        self.assertEqual(st["monthly_failures"], {"2026-12": 1})
        self.assertTrue(any("1/2" in w for w in warnings))
        self.assertTrue(manager.monthly_due(st, "2026-12-12"))   # next weekly run tries again

    def test_gives_up_after_max_attempts_until_next_month(self):
        st = {**STATE, "monthly_failures": {"2026-12": manager.MONTHLY_MAX_ATTEMPTS}}
        self.assertFalse(manager.monthly_due(st, "2026-12-19"))
        self.assertTrue(manager.monthly_due(st, "2027-01-02"))

    def test_success_marks_the_month_done(self):
        st = dict(STATE)
        run_review(st, '{"lessons_md": ""}')
        self.assertEqual(st["last_monthly_review"], "2026-12-05")
        self.assertFalse(manager.monthly_due(st, "2026-12-12"))

    def test_token_cap_is_generous_and_configurable(self):
        self.assertEqual(run_review(dict(STATE), '{"lessons_md": ""}')[2]["max_tokens"], 8000)
        self.assertEqual(run_review(dict(STATE), '{"lessons_md": ""}', cfg={"monthly_review_max_tokens": 5000})[2]["max_tokens"], 5000)


if __name__ == "__main__":
    unittest.main()
