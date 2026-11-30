import unittest
from datetime import datetime, timezone
from sadovod_max.report_service import make_report, publication_count, most_recent_baseline

def msg(mid, millis):
    return {"body": {"mid": mid, "text": "Post"}, "timestamp": millis, "stat": {"views": 12}}

class ReportsTest(unittest.TestCase):
    def test_dedupes_posts(self):
        self.assertEqual(publication_count([msg("x",100),msg("x",100),msg("y",200)],0,300),2)

    def test_normalized_history_is_counted_once(self):
        history=[
            {"message_id": "m1", "created_at_ms": 100},
            {"message_id": "m1", "created_at_ms": 100},
            {"message_id": "m2", "created_at_ms": 200},
            {"message_id": "m3", "created_at_ms": 400}
        ]
        self.assertEqual(publication_count(history, 0, 300), 2)

    def test_baseline_requires_prior_timestamp(self):
        self.assertIsNone(most_recent_baseline([{"observed_at_ms":200}],100))

    def test_evening_handles_no_prior_stats(self):
        now=datetime(2026,12,1,15,0,tzinfo=timezone.utc)
        rows=[{"number":3,"date":"2026-12-02","topic":"Инжир","status":"unverified"}]
        text=make_report("evening",now,[],{"subscribers_count":100,"views_total":1000},[],rows)
        self.assertIn("Инжир",text)
        self.assertIn("недоступен",text)
        self.assertIn("План на завтра",text)

    def test_weekly_is_sunday(self):
        now=datetime(2026,12,6,5,0,tzinfo=timezone.utc)
        text=make_report("weekly",now,[],{"subscribers_count":100},[],[])
        self.assertIn("неделю",text)

if __name__=="__main__":
    unittest.main()
