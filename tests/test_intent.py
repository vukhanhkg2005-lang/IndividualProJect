import unittest
from src.intent import HOLD, answer, classify


class IntentTest(unittest.TestCase):
    def test_sensitive_topics_stop_locally(self):
        self.assertEqual(answer("Nói về thể chế chính trị khi đi sạc", None), HOLD)
        self.assertEqual(answer("lich su lanh tho", None), HOLD)

    def test_itinerary_facts(self):
        trip = dict(state="active", soc=58, weather="rain",
                    active=dict(stops=[], min_soc=13, total_min=17))
        self.assertEqual(classify("Pin còn bao nhiêu"), "energy")
        self.assertIn("13%", answer("Pin còn bao nhiêu", trip))
        self.assertIn("mưa", answer("Trời mưa ảnh hưởng thế nào", trip))

    def test_pending_suppresses_old_facts(self):
        self.assertIn("duyệt", answer("pin còn bao nhiêu", {"state": "pending"}))
