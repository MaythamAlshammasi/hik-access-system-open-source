from datetime import date

_SCHEMA = "https://adaptivecards.io/schemas/adaptive-card.json"
_VER = "1.2"


def _card(body: list) -> dict:
    return {"type": "AdaptiveCard", "$schema": _SCHEMA, "version": _VER, "body": body}


def help_card(override_title: str | None = None, override_text: str | None = None):
    if override_title is not None and override_text is not None:
        return _card([
            {"type": "TextBlock", "text": override_title, "weight": "bolder", "size": "large"},
            {"type": "TextBlock", "text": override_text, "wrap": True},
        ])
    return _card([
        {"type": "TextBlock", "text": "Hik Access Bot \u2014 Commands", "weight": "bolder", "size": "large"},
        {"type": "FactSet", "facts": [
            {"title": "attendance [date]", "value": "Attendance summary"},
            {"title": "attendance name", "value": "Employee 30-day history"},
            {"title": "access [date]", "value": "Recent access events"},
            {"title": "employee name", "value": "Employee details"},
            {"title": "late [date]", "value": "Late arrivals"},
            {"title": "health", "value": "Device status"},
            {"title": "help", "value": "This card"},
        ]},
    ])


def attendance_summary_card(records: list[dict], day: date, total: int, present: int, late: int, absent: int):
    lines = [f"{r['full_name']} ({r['employee_number']})" for r in records]
    body = [
        {"type": "TextBlock", "text": f"Attendance \u2014 {day}", "weight": "bolder", "size": "medium"},
        {"type": "FactSet", "facts": [
            {"title": "Total", "value": str(total)},
            {"title": "Present", "value": str(present)},
            {"title": "Late", "value": str(late)},
            {"title": "Absent", "value": str(absent)},
        ]},
        {"type": "Separator"},
    ]
    for i, r in enumerate(records):
        line = f"{r['full_name']} ({r['employee_number']})"
        if r["attendance_status"] != "ABSENT":
            line += f"  {r.get('first_entry','')} \u2192 {r.get('last_exit','')}"
            if r.get("total_hours"):
                line += f"  ({r['total_hours']}h)"
        body.append({"type": "TextBlock", "text": line, "wrap": True, "spacing": "small"})
    return _card(body)


def employee_card(emp: dict):
    return _card([
        {"type": "TextBlock", "text": emp["full_name"], "weight": "bolder", "size": "large"},
        {"type": "FactSet", "facts": [
            {"title": "Number", "value": emp["employee_number"]},
            {"title": "Department", "value": emp["department"]},
            {"title": "Email", "value": emp["email"]},
            {"title": "Status", "value": emp.get("status", "active")},
        ]},
    ])


def employee_attendance_card(records: list[dict], employee_name: str, start: date, end: date):
    body = [
        {"type": "TextBlock", "text": f"{employee_name} \u2014 {start} to {end}", "weight": "bolder", "size": "medium"},
        {"type": "Separator"},
    ]
    for r in records:
        line = f"{r['attendance_date']}  {r['attendance_status']}"
        if r["attendance_status"] != "ABSENT":
            line += f"  {r.get('first_entry','')} \u2192 {r.get('last_exit','')}"
            if r.get("total_hours"):
                line += f"  ({r['total_hours']}h)"
        body.append({"type": "TextBlock", "text": line, "wrap": True, "spacing": "small"})
    return _card(body)


def access_events_card(events: list[dict], day: str):
    body = [
        {"type": "TextBlock", "text": f"Access Events \u2014 {day}", "weight": "bolder", "size": "medium"},
        {"type": "TextBlock", "text": f"Showing {min(len(events), 20)} of {len(events)} events", "isSubtle": True, "size": "small"},
        {"type": "Separator"},
    ]
    for ev in events[:20]:
        body.append({
            "type": "TextBlock",
            "text": f"{ev['timestamp']}  |  {ev['full_name']}  |  {ev['event_type']}",
            "wrap": True, "spacing": "small",
        })
    return _card(body)


def late_arrivals_card(records: list[dict], day: date):
    body = [
        {"type": "TextBlock", "text": f"Late Arrivals \u2014 {day}", "weight": "bolder", "size": "medium"},
    ]
    if not records:
        body.append({"type": "TextBlock", "text": "No late arrivals", "size": "medium"})
        return _card(body)
    body.append({"type": "TextBlock", "text": f"{len(records)} employee(s) arrived late", "isSubtle": True})
    body.append({"type": "Separator"})
    for r in records:
        body.append({
            "type": "TextBlock",
            "text": f"{r['full_name']} ({r['employee_number']}) \u2014 arrived {r.get('first_entry','?')}, {r.get('total_hours','?')}h",
            "wrap": True, "spacing": "small",
        })
    return _card(body)


def health_card(device_info: dict):
    online = device_info.get("online", False)
    return _card([
        {"type": "TextBlock", "text": "Device Health", "weight": "bolder", "size": "large"},
        {"type": "TextBlock", "text": "ONLINE" if online else "OFFLINE", "weight": "bolder", "isSubtle": not online},
        {"type": "FactSet", "facts": [
            {"title": "Host", "value": device_info.get("host", "N/A")},
            {"title": "Port", "value": str(device_info.get("port", ""))},
            {"title": "Serial", "value": device_info.get("serial", "N/A")},
            {"title": "Message", "value": device_info.get("message", "")},
        ]},
    ])


def error_card(message: str):
    return _card([
        {"type": "TextBlock", "text": "Error", "weight": "bolder", "size": "medium"},
        {"type": "TextBlock", "text": message, "wrap": True},
    ])


def ai_response_card(text: str):
    return _card([
        {"type": "TextBlock", "text": text, "wrap": True},
    ])


def attachment(content: dict) -> dict:
    return {
        "type": "message",
        "attachments": [
            {"contentType": "application/vnd.microsoft.card.adaptive", "content": content},
        ],
    }
