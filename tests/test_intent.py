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

    def test_charging_stop_plan_uses_only_approved_trip_facts(self):
        trip = dict(state="active", soc=42, weather="dry", active=dict(
            stops=[dict(name="Thủ Đức", queue_min=18, charge_min=35, amenity="Highlands Coffee")],
            min_soc=12, total_min=200))
        charge = answer("Tôi chờ trụ và sạc tổng cộng bao lâu?", trip)
        self.assertIn("18 phút", charge)
        self.assertIn("35 phút", charge)
        self.assertIn("53 phút", charge)
        self.assertLessEqual(len(charge), 160)
        activity = answer("Tôi nên làm gì trong lúc sạc?", trip)
        self.assertIn("Highlands Coffee", activity)
        self.assertIn("35 phút", activity)
        self.assertLessEqual(len(activity), 160)

    def test_no_stop_does_not_invent_a_charging_activity(self):
        trip = dict(state="active", soc=80, weather="dry", active=dict(
            stops=[], min_soc=20, total_min=80))
        self.assertIn("không cần sạc", answer("Sạc mất bao lâu?", trip))
        self.assertIn("không cần sạc", answer("Làm gì trong lúc sạc?", trip))

    def test_activity_reply_uses_edited_stop_and_keeps_timing(self):
        activity = dict(name="Quán cà phê " * 20, walk_min=4, total_min=23, spare_min=7)
        trip = dict(state="pending", previous_plan={"safe": True}, proposal=dict(
            charge_adjustment={"station_id": "b"},
            stops=[dict(id="a", name="Trạm A", charge_min=10),
                   dict(id="b", name="Trạm B", charge_min=30, activity=activity)]))
        reply = answer("Tôi nên làm gì trong lúc sạc?", trip)
        self.assertIn("Phương án mới", reply)
        self.assertIn("23 phút, dư 7 phút", reply)
        self.assertLessEqual(len(reply), 160)
