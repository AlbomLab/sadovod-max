import unittest
from datetime import datetime, timezone
from sadovod_max.notification_job import run_notification, delivery_key, GROUP_ID

class FakeOutbox:
    def __init__(self):
        self.keys=set()
        self.sent=[]
        self.failed=[]
    def claim(self,key):
        if key in self.keys: return False
        self.keys.add(key)
        return True
    def success(self,key,result):
        self.sent.append(key)
    def failure(self,key,reason):
        self.failed.append((key,reason))

class NotificationJobTests(unittest.TestCase):
    now = datetime(2026,12,1,15,0,tzinfo=timezone.utc)
    snapshot = {"subscribers_count":12, "views_total":110}
    def invoke(self, outbox, transport, enabled=True):
        return run_notification("evening",self.now,[],self.snapshot,[],[],
                                transport=transport,outbox=outbox,enabled=enabled)
    def test_disabled_does_not_send(self):
        calls=[]
        result=self.invoke(FakeOutbox(),lambda chat,text:calls.append(chat),False)
        self.assertEqual(result["status"],"disabled")
        self.assertEqual(calls,[])
    def test_delivery_claimed_only_once(self):
        calls=[]
        outbox=FakeOutbox()
        sender=lambda chat,text:calls.append((chat,text))
        self.assertEqual(self.invoke(outbox,sender)["status"],"sent")
        self.assertEqual(self.invoke(outbox,sender)["status"],"already_claimed")
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0][0],GROUP_ID)
    def test_failure_recorded_no_secret_logged(self):
        outbox=FakeOutbox()
        def failed_sender(chat,text): raise RuntimeError("token=redacted")
        result=self.invoke(outbox,failed_sender)
        self.assertEqual(result["status"],"send_failed")
        self.assertNotIn("token",str(result))
        self.assertEqual(outbox.failed[0][1],"RuntimeError")
    def test_wrong_destination_rejected(self):
        with self.assertRaises(Exception):
            run_notification("evening",self.now,[],self.snapshot,[],[],
                             transport=lambda a,b: None,outbox=FakeOutbox(),
                             enabled=True,destination_chat_id=-123)
if __name__=="__main__":
    unittest.main()
