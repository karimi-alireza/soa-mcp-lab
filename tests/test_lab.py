import unittest

from agents import InventoryAgent, PickupAgent
from bus import connect, translate, validate_reply
from demo import fixture


class TranslationTests(unittest.TestCase):
    def test_public_contract(self):
        self.assertEqual(translate("schedule", {"ticket": "t1", "slot": "09:00"}),
                         ("pickup", "book", {"reference": "t1", "time": "09:00"}))

    def test_reject_wrong_booking(self):
        for ref, time in [("t2", "09:00"), ("t1", "15:00")]:
            with self.assertRaises(ValueError):
                validate_reply("schedule", {"ticket": "t1", "slot": "09:00"},
                               {"status": "booked", "reference": ref, "time": time})

    def test_reject_missing_ticket(self):
        with self.assertRaises(ValueError):
            validate_reply("reserve", {"equipment": "meter", "count": 1},
                           {"status": "held", "item": "meter", "quantity": 1})

    def test_invalid_requests(self):
        for action, payload in [
            ("run", {}), ("schedule", {"ticket": "t1"}),
            ("reserve", {"equipment": "meter", "count": 0}),
            ("reserve", {"equipment": "meter", "count": True}),
            ("close", {"ticket": "x", "accept": "false"}),
        ]:
            with self.subTest(action=action, payload=payload):
                with self.assertRaises(ValueError):
                    translate(action, payload)


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_confirmation(self):
        trace = []
        async with connect(trace) as bus:
            store = InventoryAgent(bus, PickupAgent(bus, fixture), fixture)
            result = await store.request("wave", "afternoon")
            self.assertEqual(result["inventory"], {"status": "confirmed", "remaining": 0})
            self.assertEqual(result["pickup"]["time"], "15:00")
            self.assertEqual(trace[1]["result"]["ticket"], result["pickup"]["reference"])
            self.assertEqual([e["tool"] for e in trace if "tool" in e],
                             ["hold", "book", "finish"])

    async def test_insufficient_stock_skips_pickup(self):
        trace = []
        async with connect(trace) as bus:
            store = InventoryAgent(bus, PickupAgent(bus, fixture), fixture)
            result = await store.request("wave", "afternoon", 2)
            self.assertEqual(result, {"status": "unavailable", "available": 1})
            self.assertFalse(any(e.get("endpoint") == "pickup" for e in trace))

    async def test_busy_slot_releases_hold(self):
        async with connect([]) as bus:
            await bus.send("schedule", ticket="prior", slot="15:00")
            store = InventoryAgent(bus, PickupAgent(bus, fixture), fixture)
            result = await store.request("wave", "afternoon")
            self.assertEqual(result["pickup"]["status"], "busy")
            self.assertEqual(result["inventory"], {"status": "released", "remaining": 1})

    async def test_model_failure_releases_hold(self):
        async def fail(prompt, options):
            raise RuntimeError("model unavailable")

        async with connect([]) as bus:
            store = InventoryAgent(bus, PickupAgent(bus, fail), fixture)
            with self.assertRaises(RuntimeError):
                await store.request("wave", "afternoon")
            self.assertEqual(bus.trace[-1]["result"], {"status": "released", "remaining": 1})

    async def test_invalid_slot_is_a_tool_fault(self):
        async with connect([]) as bus:
            with self.assertRaises(ValueError):
                await bus.send("schedule", ticket="test", slot="22:00")
            self.assertEqual(bus.trace[-1]["fault"], "ValueError")

    async def test_repeated_release_does_not_inflate_stock(self):
        async with connect([]) as bus:
            held = await bus.send("reserve", equipment="scope", count=1)
            result = await bus.send("close", ticket=held["ticket"], accept=False)
            self.assertEqual(result["status"], "released")
            with self.assertRaises(ValueError):
                await bus.send("close", ticket=held["ticket"], accept=False)
            retry = await bus.send("reserve", equipment="scope", count=2)
            self.assertEqual(retry["available"], 1)
