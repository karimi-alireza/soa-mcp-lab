"""Small Synapse-style proxy with a fixed mediation sequence and endpoint registry."""
import asyncio
import json
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
# Public action -> logical endpoint, tool, mapping from public to private fields.
ROUTES = {
    "reserve": ("inventory", "hold", {"equipment": "item", "count": "quantity"}),
    "schedule": ("pickup", "book", {"ticket": "reference", "slot": "time"}),
    "close": ("inventory", "finish", {"ticket": "ticket", "accept": "confirm"}),
}


def translate(action, payload):
    if action not in ROUTES:
        raise ValueError("unknown action")
    name, tool, mapping = ROUTES[action]
    if set(payload) != set(mapping):
        raise ValueError("unexpected fields")
    if action == "reserve" and (type(payload["count"]) is not int or payload["count"] < 1):
        raise ValueError("count must be a positive integer")
    if action == "close" and type(payload["accept"]) is not bool:
        raise ValueError("accept must be boolean")
    return name, tool, {target: payload[source] for source, target in mapping.items()}


def validate_reply(action, payload, data):
    """Check correlation before passing a reply back to the caller."""
    allowed = {
        "reserve": {"held", "unavailable"},
        "schedule": {"booked", "busy"},
        "close": {"confirmed" if payload.get("accept") else "released"},
    }
    status = data.get("status")
    if status not in allowed[action]:
        raise ValueError("unexpected reply status")
    if status == "booked" and (
        data.get("reference") != payload["ticket"]
        or data.get("time") != payload["slot"]
    ):
        raise ValueError("booked reply mismatch")
    if status == "held" and (
        not data.get("ticket") or data.get("item") != payload["equipment"]
        or data.get("quantity") != payload["count"]
    ):
        raise ValueError("held reply mismatch")
    return data


class Proxy:
    def __init__(self, registry, trace):
        self.registry = registry
        self.trace = trace

    async def send(self, action, **payload):
        # inSequence: validate, translate, route. outSequence: extract, log, return.
        try:
            name, tool, args = translate(action, payload)
            async with asyncio.timeout(10):
                answer = await self.registry[name].call_tool(tool, arguments=args)
            if answer.isError:
                raise ValueError("MCP tool rejected the call")
            data = answer.structuredContent
            if data is None:
                data = json.loads(answer.content[0].text)
            if not isinstance(data, dict) or "status" not in data:
                raise ValueError("invalid tool response")
            validate_reply(action, payload, data)
            self.trace.append({"endpoint": name, "tool": tool, "arguments": args, "result": data})
            return data
        except Exception as exc:
            self.trace.append({"fault": type(exc).__name__, "action": action})
            raise


@asynccontextmanager
async def connect(trace):
    registry = {}
    async with AsyncExitStack() as stack:
        for name in ("inventory", "pickup"):
            params = StdioServerParameters(command=sys.executable, args=[str(ROOT / f"{name}.py")])
            streams = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(*streams))
            await session.initialize()
            tools = {t.name for t in (await session.list_tools()).tools}
            required = {t for n, t, _ in ROUTES.values() if n == name}
            if not required <= tools:
                raise RuntimeError(f"Missing tools on {name}: {required - tools}")
            registry[name] = session
        yield Proxy(registry, trace)
