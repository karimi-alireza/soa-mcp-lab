import argparse
import asyncio
import json

from agents import InventoryAgent, PickupAgent, choose
from bus import connect


async def fixture(prompt, options):
    """Fixed decisions only for protocol testing on machines without a model."""
    return options[0] if "scope" in options else options[1]


async def main(args):
    trace = []
    decide = fixture if args.fixture else choose
    async with connect(trace) as bus:
        store = InventoryAgent(bus, PickupAgent(bus, decide), decide)
        result = await store.request(args.task, args.preference, args.count)
    print(json.dumps({"mode": "fixture" if args.fixture else "Apple Foundation Models",
                      "request": vars(args), "events": trace, "result": result}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", default="Display a voltage waveform")
    parser.add_argument("--preference", default="In the afternoon")
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--fixture", action="store_true", help="Fixed test choices without an LLM")
    asyncio.run(main(parser.parse_args()))
