import csv
import io
from datetime import date

from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.reporting_service import daily_report


async def export_attendance(
    db: AsyncSession,
    fmt: str,
    start_date: date,
    end_date: date,
    department: str | None = None,
) -> tuple:
    all_data = []
    d = start_date
    while d <= end_date:
        records = await daily_report(db, d, department)
        for r in records:
            r["date"] = d.isoformat()
            all_data.append(r)
        from datetime import timedelta
        d += timedelta(days=1)

    if fmt == "csv":
        return _to_csv(all_data)
    return _to_xlsx(all_data)


def _to_csv(data: list[dict]) -> tuple:
    output = io.StringIO()
    if data:
        writer = csv.DictWriter(output, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
    content = output.getvalue().encode("utf-8-sig")
    return io.BytesIO(content), "text/csv", "attendance_report.csv"


def _to_xlsx(data: list[dict]) -> tuple:
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance"
    if data:
        headers = list(data[0].keys())
        ws.append(headers)
        for row in data:
            ws.append([row.get(h) for h in headers])
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "attendance_report.xlsx"
