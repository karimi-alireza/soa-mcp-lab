"""Two role-specific agents exchange a hold request and a booking decision."""
import asyncio
from dataclasses import dataclass

from bus import ROOT, Proxy


async def choose(prompt, options):
    process = await asyncio.create_subprocess_exec(
        str(ROOT / "lab-model"), *options, stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(prompt.encode()), 90)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    choice = out.decode().strip()
    if process.returncode or choice not in options:
        raise RuntimeError(err.decode() or "Invalid model decision")
    return choice


@dataclass(frozen=True)
class Handoff:
    ticket: str
    item: str
    preference: str


class PickupAgent:
    def __init__(self, bus: Proxy, decide=choose):
        self.bus, self.decide = bus, decide

    async def receive(self, message: Handoff):
        prompt = (f"Pickup agent. Choose a pickup time for {message.item}. "
                  f"Customer preference: {message.preference}. Times are in 24-hour format.")
        slot = await self.decide(prompt, ("09:00", "15:00"))
        self.bus.trace.append({"agent": "pickup", "choice": slot})
        result = await self.bus.send("schedule", ticket=message.ticket, slot=slot)
        self.bus.trace.append({"from": "pickup", "to": "inventory", "reply": result})
        return result


class InventoryAgent:
    def __init__(self, bus: Proxy, peer: PickupAgent, decide=choose):
        self.bus, self.peer, self.decide = bus, peer, decide

    async def request(self, task, preference, count=1):
        prompt = (f"Inventory agent. Select the instrument needed for this task: {task}. "
                  "scope = oscilloscope, meter = multimeter.")
        item = await self.decide(prompt, ("scope", "meter"))
        self.bus.trace.append({"agent": "inventory", "choice": item})
        hold = await self.bus.send("reserve", equipment=item, count=count)
        if hold["status"] != "held":
            return hold
        msg = Handoff(hold["ticket"], hold["item"], preference)
        self.bus.trace.append({"from": "inventory", "to": "pickup", **vars(msg)})
        accept = False
        try:
            reply = await self.peer.receive(msg)
            accept = reply["status"] == "booked" and reply.get("reference") == msg.ticket
        finally:
            result = await self.bus.send("close", ticket=msg.ticket, accept=accept)
        return {"item": item, "pickup": reply, "inventory": result}
