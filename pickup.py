"""Pickup desk with one booking per slot, independent of the store."""
from typing import Literal
from mcp.server.fastmcp import FastMCP

server = FastMCP("pickup", log_level="ERROR")
bookings = {}


@server.tool()
async def book(reference: str, time: Literal["09:00", "15:00"]) -> dict:
    """Book a collection time for a store reference."""
    if time in bookings and bookings[time] != reference:
        return {"status": "busy", "time": time}
    bookings[time] = reference
    return {"status": "booked", "reference": reference, "time": time}


if __name__ == "__main__":
    server.run(transport="stdio")
