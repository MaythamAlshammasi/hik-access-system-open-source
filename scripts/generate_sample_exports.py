"""Generate sample CSV exports using the export service directly.
NOTE: XLSX exports cannot be generated on Windows Python 3.14
      due to a numpy MINGW-W64 crash (known limitation)."""

import asyncio
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./demo.db"
os.environ["SECRET_KEY"] = "some-secret-key"

from app.core.database import async_session_factory
from app.services.export_service import export_report

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "sample_exports")


async def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    today = date.today()
    start = today - timedelta(days=7)

    report_types = ["daily", "monthly", "late_arrivals", "access_logs"]

    for report_type in report_types:
        async with async_session_factory() as db:
            buf, media_type, filename = await export_report(
                db=db,
                fmt="csv",
                report_type=report_type,
                start_date=start,
                end_date=today,
                department=None,
                generated_by="admin",
            )
        filepath = os.path.join(OUTPUT_DIR, filename)
        with open(filepath, "wb") as f:
            f.write(buf.read())
        size_kb = os.path.getsize(filepath) / 1024
        print(f"  OK  {filename:45s}  {size_kb:6.1f} KiB  ({media_type})")

    print(f"\nAll CSV exports saved to: {OUTPUT_DIR}")
    print("To generate XLSX, run on Linux/Docker (avoids numpy MINGW crash).")


if __name__ == "__main__":
    print("Generating sample CSV export files...\n")
    asyncio.run(main())
