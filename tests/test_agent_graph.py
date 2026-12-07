import unittest
from copy import deepcopy

from langgraph.checkpoint.memory import MemorySaver

from src.agent.graph import AgentGraph, RequestContext
from src.planner import plan
from src.routes import Routes
from src.vehicles import VEHICLES


class AgentGraphTest(unittest.TestCase):
    def test_rejected_plan_retries_and_replays_energy(self):
        route, vehicle = Routes().select("start", "end"), VEHICLES["vf5"]
        trip = dict(soc=25, checkpoint="start", weather="dry", traffic=False, feed_available=True, statuses={})
        original = plan(route, soc=25, vehicle=vehicle)
        broken = deepcopy(original)
        broken["legs"][0]["arrival_soc"] = 4
        states = iter((broken, original))
        context = RequestContext(trip=trip, route=route, vehicle=vehicle,
                                 calculate=lambda _: (next(states), None))
        agent = AgentGraph(None, checkpointer=MemorySaver())
        result = agent.run({"action": "plan"}, context)
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["proposed_plan"], original)
        self.assertIn("incident_replan_node", {item["node"] for item in context.timing})

    def test_unusable_plan_stops_at_three_attempts(self):
        route, vehicle = Routes().select("start", "end"), VEHICLES["vf5"]
        original = plan(route, soc=25, vehicle=vehicle)
        station = original["stops"][0]["id"]
        excluded = []

        def calculate(rejected):
            excluded.append(rejected)
            return original, None

        trip = dict(soc=25, checkpoint="start", weather="dry", traffic=False,
                    feed_available=True, statuses={station: "offline"})
        context = RequestContext(trip=trip, route=route, vehicle=vehicle, calculate=calculate)
        graph = AgentGraph(None, checkpointer=MemorySaver())
        result = graph.run({"action": "incident"}, context)
        self.assertEqual(result["attempts"], 3)
        self.assertIsNone(result["proposed_plan"])
        self.assertEqual(result["violation"], "station_unavailable")
        self.assertIn(station, excluded[1])
