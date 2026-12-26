"""One process represents a lab store for the duration of a demo."""
from typing import Literal
from uuid import uuid4

from mcp.server.fastmcp import FastMCP

server = FastMCP("inventory", log_level="ERROR")
stock = {"scope": 1, "meter": 2}
holds = {}


@server.tool()
async def hold(item: Literal["scope", "meter"], quantity: int) -> dict:
    """Place an all-or-nothing hold on available equipment."""
    if quantity < 1:
        return {"status": "invalid_quantity"}
    if stock[item] < quantity:
        return {"status": "unavailable", "available": stock[item]}
    ticket = uuid4().hex[:12]
    stock[item] -= quantity
    holds[ticket] = (item, quantity)
    return {"status": "held", "ticket": ticket, "item": item, "quantity": quantity}


@server.tool()
async def finish(ticket: str, confirm: bool) -> dict:
    """Consume the hold on confirmation or restore stock on cancellation."""
    record = holds.pop(ticket, None)
    if record is None:
        return {"status": "unknown_ticket"}
    item, qty = record
    if not confirm:
        stock[item] += qty
    return {"status": "confirmed" if confirm else "released", "remaining": stock[item]}


if __name__ == "__main__":
    server.run(transport="stdio")
