"""Tests for daily/weekly notifications and queue formatting."""
import unittest
from datetime import datetime, timezone
from sadovod_max.notifications import (
    daily_window, weekly_window, format_tomorrow_notice, format_evening_digest, format_statistics,
    should_run, delta
)

class NotificationTests(unittest.TestCase):
    def test_moscow_day_is_utc_minus_three(self):
        start, end = daily_window("2026-12-01")
        self.assertEqual(end-start, 86_400_000)
        self.assertEqual(datetime.fromtimestamp(start/1000,timezone.utc).hour,21)

    def test_week_ends_sunday(self):
        start, end = weekly_window("2026-12-06")
        self.assertEqual(end-start,6*86_400_000+8*3_600_000)

    def test_schedule(self):
        def utc(y,m,d,h,minute):
            return datetime(y,m,d,h,minute,tzinfo=timezone.utc)
        self.assertFalse(should_run("morning",utc(2026,12,1,3,0)))
        self.assertTrue(should_run("evening",utc(2026,12,1,15,0)))
        self.assertTrue(should_run("weekly",utc(2026,12,6,5,0)))
        self.assertFalse(should_run("weekly",utc(2026,12,7,5,0)))
        self.assertTrue(should_run("evening",utc(2026,12,1,15,7)))
        self.assertFalse(should_run("evening",utc(2026,12,1,15,10)))
        self.assertTrue(should_run("weekly",utc(2026,12,6,5,9)))

    def test_missing_snapshot_not_faked(self):
        self.assertIsNone(delta(None,3))
        report = format_statistics("за день", 1, None, None, 120)
        self.assertIn("недоступен",report)
        self.assertIn("120",report)

    def test_evening_tomorrow(self):
        rows=[{"date":"2026-12-01","number":1,"time":"11:00","topic":"Ирга","status":"approved"}]
        self.assertIn("Ирга",format_tomorrow_notice("2026-11-30",rows))
        self.assertIn("Ирга",format_evening_digest("2026-11-30", 1, 12, 2, 120, rows))
        self.assertIn("Новых публикаций: 1",format_evening_digest("2026-11-30", 1, 12, 2, 120, rows))
        self.assertIn("не запланировано",format_tomorrow_notice("2026-12-01",rows))

if __name__=="__main__":
    unittest.main()
