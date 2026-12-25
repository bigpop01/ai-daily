from datetime import datetime
from unittest import TestCase
from unittest.mock import Mock

from scripts.morning import plan
from scripts.update import BEIJING


class MorningTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 26, 8, 15, tzinfo=BEIJING)
        self.status = {"attempts": [{"state": "ok", "checkedAt": "2026-12-26T08:04:00+08:00"}]}
        self.edition = {"updatedAt": "2026-12-26T08:04:00+08:00", "news": ["a"]}
        self.published = {"status.json": self.status, "latest.json": self.edition}
        self.online = Mock(side_effect=self.published.__getitem__)

    def decision(self, force=False):
        return plan(self.now, "08:00", self.status, self.edition, self.online, force)[0]

    def test_beijing_and_manual_override(self):
        self.now = datetime.fromisoformat("2026-12-25T23:59:59+00:00")
        self.assertEqual(self.decision(), "skip")
        self.assertEqual(self.decision(True), "refresh")
        self.online.assert_not_called()

    def test_at_eight_and_retries_for_missing_edition(self):
        self.edition["updatedAt"] = "2026-12-26T07:58:23+08:00"
        for minute in (0, 15, 35, 47):
            self.now = datetime.fromisoformat(f"2026-12-26T00:{minute:02}:00+00:00")
            for state in ("ok", "quiet", "partial", "error"):
                self.status["attempts"][0]["state"] = state
                self.assertEqual(self.decision(), "refresh")
        self.online.assert_not_called()

    def test_already_published(self):
        self.assertEqual(self.decision(), "skip")
        self.assertEqual(self.online.call_count, 2)
        self.assertEqual(self.decision(True), "refresh")

    def test_stale_website_or_log(self):
        for name in ("latest.json", "status.json"):
            original = self.published[name]
            self.published[name] = {}
            self.assertEqual(self.decision(), "republish")
            self.published[name] = original

    def test_timeout_only_republishes(self):
        self.online.side_effect = TimeoutError()
        self.assertEqual(self.decision(), "republish")

    def test_previous_day_does_not_count(self):
        self.edition["updatedAt"] = "2026-12-25T23:59:59+08:00"
        self.assertEqual(self.decision(), "refresh")
