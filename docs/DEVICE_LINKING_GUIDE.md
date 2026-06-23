# Device Linking Guide — Hikvision DS-K1T342MFWX-E1

Step-by-step to connect the physical device to the Hik Access System.

---

## Step 1: Physical Setup

- Power on the device
- Connect it to the same network as your server (or a reachable network)
- Note the device's IP address (check on the device screen: Settings → Network → IPv4)

## Step 2: Server-Side Environment Variables

Edit `.env` (copy from `.env.example` if needed):

```ini
# Device connection
DEVICE_HOST=192.168.1.100         # ← Replace with device IP
DEVICE_PORT=443                    # Default: 443 (HTTPS)
DEVICE_USERNAME=admin             # Device admin username
DEVICE_PASSWORD=your-device-pwd   # Device admin password
DEVICE_SERIAL=DSK1T3422024XXXXX   # From device sticker or web UI
DEVICE_SECRET=my-shared-secret    # ← Set this to any string you choose
DEVICE_USE_HTTPS=true             # true unless device uses HTTP
```

**Note:** The DS-K1T342MFWX-E1 uses **Digest authentication** — Basic auth is not supported.

## Step 3: Start the System

```bash
docker compose up --build -d
```

The system will automatically:
- Check device health on startup (via `/ISAPI/System/deviceInfo`)
- Configure the webhook via ISAPI (`PUT /ISAPI/Event/notification/httpHosts`)
- Connect to the device's **alertStream** for real-time events
- Start background polling for reconciliation every 60s

## Step 4: Verify Connectivity

Open `http://<server>:8000/login` and log in with the bootstrap admin credentials.

Then visit:

- **Dashboard**: `http://<server>:8000/dashboard` — shows device status (Online/Offline)
- **Device Info**: `GET /api/v1/device/info` — comprehensive device check

Expected device info output:

```json
{
  "reachable": true,
  "model": "DS-K1T342MFWX-E1",
  "serial_number": "DSK1T3422024XXXXX",
  "firmware_version": "V4.39.180",
  "device_time": "2026-06-16T...",
  "webhook_configured": true,
  "webhook_urls": ["/api/v1/access-events/webhook"],
  "errors": []
}
```

## Step 5: How Events Flow

The system uses **two channels** to capture access events:

### Primary: AlertStream (Real-Time)

```
Device ──[GET /ISAPI/Event/notification/alertStream]──→ Server
```

- The server maintains a long-lived HTTP connection to the device
- The device streams events as multipart/x-mixed-replace data
- Each event contains employee ID, verification method, and timestamp
- Events are parsed, stored, and processed for attendance in real-time
- The connection is auto-reconnected on failure (10s delay)

### Fallback: Webhook (HTTP Push)

```
Device ──[POST /api/v1/access-events/webhook]──→ Server
```

- The device pushes events as a backup channel (heartbeat every 5-10s)
- The webhook endpoint parses multipart MIME payloads
- Events with `employeeNoString` are ingested into the database

### Fallback: Polling Reconciliation

```
Server ──[POST /ISAPI/AccessControl/AccessRecord/Search]──→ Device
```

- Runs automatically every 60 seconds
- Pulls any events the alertStream or webhook might have missed
- Can also be triggered manually: `POST /api/v1/device/sync`

## Step 6: Test a Live Event

- Stand in front of the device on the **main clock screen** (not the admin menu)
- Place your finger flat on the **fingerprint sensor** below the screen
- The device should show "Access Granted" with the user's name

Check the event was captured:

```bash
curl.exe -s http://<server>:8000/api/v1/access-events?limit=5 \
  -H "Authorization: Bearer <TOKEN>"
```

Or use the dashboard at `http://<server>:8000/dashboard`.

Check audit logs for confirmation:
```bash
curl.exe -s http://<server>:8000/api/v1/audit-logs?limit=5 \
  -H "Authorization: Bearer <TOKEN>"
```

Expected audit entries: `ALERTSTREAM_ACCEPTED` for each event.

## Step 7: Sync Employees from Device

To pull the device's user list into your database:

```bash
curl -X POST http://<server>:8000/api/v1/device/sync \
  -H "Authorization: Bearer <TOKEN>"
```

This also runs automatically every 60 seconds.

---

## If Something Fails

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `/api/v1/device/health` → `online: false` | Wrong IP, port, or firewall | `ping <DEVICE_HOST>` from server |
| AlertStream connects but no events | User scanning in admin menu (not main screen) | Exit to main clock screen |
| Events arrive but show "skipped" | Employee not in our system | Create the employee or run device sync |
| Webhook returns `401` | HMAC signature mismatch | `DEVICE_SECRET` mismatch between .env and device |
| `DigestAuth` failures | Wrong credentials | Verify device admin password (device may require DIGEST, not Basic) |

## ISAPI Endpoints This Project Uses

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `GET` | `/ISAPI/System/deviceInfo` | Health check + device info |
| `GET` | `/ISAPI/System/time` | Clock drift check |
| `GET` | `/ISAPI/Event/notification/httpHosts` | Webhook config validation |
| `PUT` | `/ISAPI/Event/notification/httpHosts` | Webhook configuration |
| `GET` | `/ISAPI/Event/notification/alertStream` | Real-time event stream (primary) |
| `GET` | `/ISAPI/AccessControl/UserInfo/Count` | User count for validation |
| `POST` | `/ISAPI/AccessControl/AccessRecord/Search` | Event reconciliation (polling) |
