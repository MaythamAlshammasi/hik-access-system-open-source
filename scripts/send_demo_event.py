"""Send a signed fake Hikvision webhook event to the local FastAPI app.

Usage:
    python scripts/send_demo_event.py --employee EMP001 --event ENTRY
    python scripts/send_demo_event.py --employee EMP002 --event EXIT --timestamp "2026-06-08T17:10:00+03:00"
    python scripts/send_demo_event.py --employee EMP003 --event ACCESS_DENIED --method card
"""

import argparse
import hashlib
import hmac
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
from app.core.config import settings

SUPPORTED_EVENTS = ("ENTRY", "EXIT", "ACCESS_DENIED")


def sign_payload(payload: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Send a signed demo webhook event")
    parser.add_argument("--employee", required=True, help="Employee number (e.g. EMP001)")
    parser.add_argument("--event", required=True, choices=SUPPORTED_EVENTS, help="Event type")
    parser.add_argument("--timestamp", default=None, help="ISO timestamp (default: now UTC)")
    parser.add_argument("--method", default="face", help="Access method (face, card, fingerprint)")
    parser.add_argument("--device", default="DEMO-SN-001", help="Device serial number")
    parser.add_argument("--url", default="http://127.0.0.1:8000/api/v1/access-events/webhook", help="Webhook URL")
    args = parser.parse_args()

    secret = settings.device_secret
    if not secret:
        print("[ERROR] DEVICE_SECRET is not set in your .env or environment")
        sys.exit(1)

    ts = args.timestamp or datetime.now(timezone.utc).isoformat()

    body = {
        "employee_number": args.employee,
        "event_type": args.event,
        "method": args.method,
        "timestamp": ts,
        "device_serial": args.device,
    }

    raw = json.dumps(body, separators=(",", ":")).encode()
    sig = sign_payload(raw, secret)

    print(f"→ Sending {args.event} for {args.employee} at {ts}")
    print(f"  Payload: {body}")
    print(f"  Signature: {sig[:16]}...")

    try:
        r = httpx.post(args.url, content=raw, headers={
            "Content-Type": "application/json",
            "X-Event-Signature": sig,
        })
        print(f"  Status: {r.status_code}")
        print(f"  Response: {r.text[:200]}")
    except httpx.RequestError as e:
        print(f"[ERROR] Could not reach {args.url}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
