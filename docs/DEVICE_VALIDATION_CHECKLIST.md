# DEVICE VALIDATION CHECKLIST — Hikvision DS-K1T342MFWX-E1

Use this checklist during integration testing with the physical Hikvision device.
Mark items as completed when verified.

---

## Prerequisites

- [ ] Device DS-K1T342MFWX-E1 is powered on and connected to the network
- [ ] Device IP address is reachable from the server (ping test)
- [ ] Device admin credentials (username/password) are verified
- [ ] ISAPI interface is enabled on the device
- [ ] Device clock is synchronized via NTP
- [ ] Device timezone matches `TIMEZONE` setting (default: Asia/Riyadh)
- [ ] `DEVICE_USE_HTTPS` matches the device's protocol configuration
- [ ] Firewall allows server → device traffic (port 443 or configured port)

## Environment Configuration

- [ ] `DEVICE_HOST` set to device IP/hostname
- [ ] `DEVICE_PORT` set correctly (default: 443)
- [ ] `DEVICE_USERNAME` / `DEVICE_PASSWORD` set correctly
- [ ] `DEVICE_SERIAL` matches device serial number
- [ ] `DEVICE_SECRET` set to a non-empty value (webhook signing key)
- [ ] `DEVICE_USE_HTTPS` is correct (true for HTTPS, false for HTTP)
- [ ] `.env` file is NOT committed to version control
- [ ] `docker-compose.yml` environment section includes all device variables

## ISAPI Connectivity

- [ ] Device health endpoint (`GET /api/v1/device/health`) returns `{"online": true}`
- [ ] Device sync (`POST /api/v1/device/sync`) retrieves access records
- [ ] Error handling: sync returns `{"status": "failed"}` with error message if device unreachable
- [ ] Face/credential data can be enumerated (read-only — no modification)

## Webhook (Push) Integration

- [ ] Device is configured to POST events to `http://SERVER:8000/api/v1/access-events/webhook`
- [ ] Device signs each event with HMAC-SHA256 using `DEVICE_SECRET` in `X-Event-Signature` header
- [ ] Webhook endpoint returns `201 {"status": "accepted"}` for valid events
- [ ] Webhook endpoint returns `201 {"status": "skipped"}` for duplicate `event_id`
- [ ] Webhook endpoint returns `401` for invalid/missing signature
- [ ] Webhook endpoint returns `201 {"status": "skipped"}` for unknown `employee_number` (with WEBHOOK_SKIPPED audit log)

## Reconciliation (Pull)

- [ ] Manual sync pulls pending events from device
- [ ] Background polling discovers new events every 60s
- [ ] No data loss when webhook is temporarily unavailable
- [ ] Duplicate events are skipped during reconciliation

## Attendance Engine

- [ ] ENTRY event creates attendance record with status PRESENT (if before 09:00)
- [ ] ENTRY event creates attendance record with status LATE (if after 09:00)
- [ ] EXIT event updates `last_exit` and calculates `total_hours`
- [ ] Cross-midnight: entry at 02:00 UTC (05:00 Riyadh) maps to previous attendance date
- [ ] Late threshold respects `LATE_THRESHOLD_HOUR` / `LATE_THRESHOLD_MINUTE` settings

## Dashboard

- [ ] Device health indicator shows online/offline
- [ ] Recent events appear on dashboard
- [ ] Employee presence reflects current attendance state

## Reports

- [ ] Daily report includes device-generated events
- [ ] Late arrivals report correctly identifies late entries
- [ ] Monthly summary aggregates device data correctly

## Security Verification

- [ ] Webhook signature verification passes (cannot spoof events without `DEVICE_SECRET`)
- [ ] ISAPI communication uses HTTPS with valid certificate
- [ ] Device admin credentials are stored in environment only (`.env` or Docker environment)
- [ ] No device credentials appear in logs, database, or API responses

## Fallback Behavior

- [ ] Application starts without the device (device offline at startup)
- [ ] Device health endpoint returns `{"online": false}` gracefully
- [ ] Manual data entry still works when device is offline
- [ ] Reports return data from webhook events even if device sync fails
