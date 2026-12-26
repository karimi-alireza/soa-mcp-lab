# Cursor CLI review of the reply mediator

Cursor CLI 2026.12.23-045d656, ask mode. Prompt:

> Do not run commands or edit files. For a small Python Synapse-style ESB, write a compact reusable validate_reply(action, payload, data) mediator for the outSequence in bus.py. Reject a booked reply if its reference or time differs from the original schedule request ticket or slot, and reject a held reply with missing ticket. Return only Python code with ValueError on mismatch. Use no external dependencies.

Response:

```python
def validate_reply(action, payload, data):
    status = data.get("status")
    if status == "booked" and (
        data.get("reference") != payload.get("ticket")
        or data.get("time") != payload.get("slot")
    ):
        raise ValueError("booked reply mismatch")
    if status == "held" and not data.get("ticket"):
        raise ValueError("held reply missing ticket")
    return data
```

Review: the proposal does not use action. The version in bus.py also checks the
allowed statuses for each operation, matches the reserved item and quantity,
and distinguishes confirmation from release. The tests include incorrect
references, wrong pickup times and missing hold tickets.
