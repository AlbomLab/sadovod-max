import unittest
from unittest.mock import patch
from sadovod_max.max_delivery import send_max_message, MAXDeliveryError

class TransportTests(unittest.TestCase):
    def test_reject_wrong_chat_id(self):
        with self.assertRaises(ValueError):
            send_max_message(-123, "text", token="dummy")
    def test_reject_non_group(self):
        with self.assertRaises(ValueError):
            send_max_message(123, "text", token="dummy")
    def test_reject_empty_text(self):
        with self.assertRaises(ValueError):
            send_max_message(-81819120849473, "", token="dummy")
    def test_missing_token(self):
        with patch.dict("os.environ", {"MAX_TOKEN": ""}):
            with self.assertRaises(MAXDeliveryError):
                send_max_message(-81819120849473, "hello")
if __name__ == "__main__":
    unittest.main()
