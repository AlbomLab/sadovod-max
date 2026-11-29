import json
import pathlib
import unittest

from sadovod_max.history import merge_posts, next_page_before, schedule_rows

ROOT = pathlib.Path(__file__).resolve().parent.parent

class HistoryTests(unittest.TestCase):
    def test_deduplicates_by_message_id(self):
        msg = lambda mid, time: {"body": {"mid": mid, "text": mid}, "timestamp": time}
        result = merge_posts([[msg("a", 200), msg("b", 100)], [msg("b", 100)]])
        self.assertEqual([p["message_id"] for p in result], ["b", "a"])

    def test_pagination(self):
        self.assertEqual(next_page_before([{"timestamp": 10}, {"timestamp": 20}]), 9)
        with self.assertRaises(ValueError):
            next_page_before([{"timestamp": 20}], prior=10)

    def test_plan(self):
        plan = json.loads((ROOT / "calendar_plan.json").read_text())
        rows = schedule_rows(plan)
        self.assertEqual(len(rows), 20)
        self.assertTrue(all(row["status"] == "unverified" for row in rows))

if __name__ == "__main__":
    unittest.main()
