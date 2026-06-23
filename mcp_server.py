import json
import sys
from datetime import date, datetime

from app.core.database import async_session_factory
from mcp_tools import (
    who_is_in_now,
    is_employee_in,
    late_arrivals,
    weekly_report,
    access_logs,
    employee_lookup,
    health,
    recent_events,
)

TOOLS_METADATA = [
    {
        "name": "who_is_in_now",
        "description": "List all employees currently in the building based on today's access events",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "is_employee_in",
        "description": "Check if a specific employee is currently in the building",
        "inputSchema": {
            "type": "object",
            "properties": {
                "employee_number": {"type": "string", "description": "Employee number to check"},
            },
            "required": ["employee_number"],
        },
    },
    {
        "name": "late_arrivals",
        "description": "List employees who arrived late within a date range",
        "inputSchema": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "format": "date", "description": "Start date (YYYY-MM-DD)"},
                "end_date": {"type": "string", "format": "date", "description": "End date (YYYY-MM-DD)"},
                "department": {"type": "string", "description": "Filter by department (optional)"},
            },
            "required": ["start_date", "end_date"],
        },
    },
    {
        "name": "weekly_report",
        "description": "Get attendance report for the current week (Monday to Sunday)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "department": {"type": "string", "description": "Filter by department (optional)"},
            },
            "required": [],
        },
    },
    {
        "name": "access_logs",
        "description": "Query access events (entry/exit) within a time range",
        "inputSchema": {
            "type": "object",
            "properties": {
                "start": {"type": "string", "format": "datetime", "description": "Start datetime (ISO 8601)"},
                "end": {"type": "string", "format": "datetime", "description": "End datetime (ISO 8601)"},
                "department": {"type": "string", "description": "Filter by department (optional)"},
                "limit": {"type": "integer", "description": "Max records to return (default 50)"},
            },
            "required": ["start", "end"],
        },
    },
    {
        "name": "employee_lookup",
        "description": "Look up an employee by number, name, or partial name",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Employee number or name to search"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "health",
        "description": "Check device health and system status",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "recent_events",
        "description": "Get the most recent access events from the last N minutes",
        "inputSchema": {
            "type": "object",
            "properties": {
                "minutes": {"type": "integer", "description": "Minutes to look back (default 60)"},
                "limit": {"type": "integer", "description": "Max events to return (default 20)"},
            },
            "required": [],
        },
    },
]


def _parse_date(val: str) -> date:
    return date.fromisoformat(val)


def _parse_datetime(val: str) -> datetime:
    return datetime.fromisoformat(val)


def _get_error(message: str, code: int = -32603, request_id=None) -> dict:
    return {"jsonrpc": "2.0", "error": {"code": code, "message": message}, "id": request_id}


def _get_result(result, request_id=None) -> dict:
    return {"jsonrpc": "2.0", "result": result, "id": request_id}


async def handle_request(request: dict) -> dict:
    method = request.get("method")
    params = request.get("params", {})
    request_id = request.get("id")

    if method == "tools/list":
        return _get_result({"tools": TOOLS_METADATA}, request_id)

    if method not in [t["name"] for t in TOOLS_METADATA]:
        return _get_error(f"Method not found: {method}", -32601, request_id)

    async with async_session_factory() as db:
        try:
            if method == "who_is_in_now":
                result = await who_is_in_now(db)
            elif method == "is_employee_in":
                result = await is_employee_in(db, params.get("employee_number", ""))
            elif method == "late_arrivals":
                result = await late_arrivals(
                    db,
                    start_date=_parse_date(params["start_date"]),
                    end_date=_parse_date(params["end_date"]),
                    department=params.get("department"),
                )
            elif method == "weekly_report":
                result = await weekly_report(db, department=params.get("department"))
            elif method == "access_logs":
                result = await access_logs(
                    db,
                    start=_parse_datetime(params["start"]),
                    end=_parse_datetime(params["end"]),
                    department=params.get("department"),
                    limit=params.get("limit", 50),
                )
            elif method == "employee_lookup":
                result = await employee_lookup(db, query=params.get("query", ""))
            elif method == "health":
                result = await health()
            elif method == "recent_events":
                result = await recent_events(
                    db,
                    minutes=params.get("minutes", 60),
                    limit=params.get("limit", 20),
                )
            else:
                return _get_error(f"Method not found: {method}", -32601, request_id)
            return _get_result(result, request_id)
        except Exception as e:
            return _get_error(str(e), -32603, request_id)


async def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = await handle_request(request)
        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
