# Hikvision Device Setup

## Supported Devices

- **DS-K1T342MFWX-E1** — Face Recognition Door Station (primary target) — [Product Page](https://www.hikvision.com/en/products/access-control-solutions/facial-recognition-terminals/ds-k1t342mfwx-e1/)
- Other Hikvision devices supporting [ISAPI](https://www.hikvision.com/en/support/developer-platform/isapi/) protocol should work with minimal changes
- See [Hikvision Developer Platform](https://www.hikvision.com/en/support/developer-platform/) for device compatibility

## Network Configuration

### Prerequisites

1. The Hikvision device and the Hik Access System server must be on the same network (or connected via VPN).
2. The device must have ISAPI access enabled.
3. Port 443 (HTTPS) must be open between the server and the device (default).

### Device Network Settings

1. Access the device web interface (enter the device IP in a browser).
2. Go to **Configuration → Network → TCP/IP**.
3. Assign a static IP address.
4. Go to **Configuration → Network → Advanced Settings**.
5. Ensure **ISAPI** is enabled under platform access.

## ISAPI Configuration

The system communicates with the device via Hikvision's ISAPI (Integration Security API) protocol.

### Configure in `.env`

```ini
DEVICE_HOST=192.168.1.100
DEVICE_PORT=443
DEVICE_USERNAME=admin
DEVICE_PASSWORD=StrongPassword123
DEVICE_SERIAL=DS-K1T342MFWX-E1-XXXXXXXXXXXXXX
DEVICE_SECRET=my-webhook-secret
DEVICE_USE_HTTPS=true
```

| Variable | Description |
|----------|-------------|
| `DEVICE_HOST` | IP address of the device |
| `DEVICE_PORT` | HTTPS port (default 443, use 80 for HTTP) |
| `DEVICE_USERNAME` | Device admin username (default: `admin`) |
| `DEVICE_PASSWORD` | Device admin password |
| `DEVICE_SERIAL` | Serial number from the device label or web interface |
| `DEVICE_SECRET` | Shared secret for webhook HMAC signature verification |
| `DEVICE_USE_HTTPS` | `true` for HTTPS, `false` for HTTP |

> **Security Note**: Device credentials are stored only in environment variables — never in the database.

## ISAPI Protocol

The system communicates with the device using Hikvision's [ISAPI](https://www.hikvision.com/en/support/developer-platform/isapi/) (Integration Security API) protocol over HTTP/HTTPS.

**Key ISAPI endpoints used:**

| Operation | ISAPI Endpoint |
|-----------|---------------|
| Health check | `PUT /ISAPI/System/deviceInfo` |
| Search access records | `POST /ISAPI/AccessControl/AccessRecord/Search` |
| Remote unlock | `PUT /ISAPI/AccessControl/RemoteControl/door/{id}` |
| Search users | `POST /ISAPI/AccessControl/UserInfo/Search` |
| Get device info | `GET /ISAPI/System/deviceInfo` |
| Get snapshots | `GET /ISAPI/Intelligent/FDLib/FaceDataRecord?format=json` |

## Digest Authentication

The Hikvision adapter uses HTTP [Digest Authentication](https://developer.mozilla.org/en-US/docs/Web/HTTP/Authentication#digest_authentication) (via `httpx.DigestAuth`) for all ISAPI requests. This is more secure than Basic Auth as the password is never sent in plain text.

The adapter handles:
- Automatic digest challenge/response
- Session management per request
- Certificate verification disabled (`verify=False`) for self-signed device certificates

## alertStream vs Webhook

The system supports two methods of receiving access events from the device:

### Method 1: Webhook (Recommended)

The device sends HTTP POST requests to the system when access events occur.

1. Configure the webhook URL on the device:
   - Go to **Configuration → Network → Advanced Settings → ISAPI**
   - Set the event notification URL to: `http://your-server:8000/api/v1/access-events/webhook`
2. The system verifies events using HMAC-SHA256 signatures (configured via `DEVICE_SECRET`).
3. See [Hikvision Event Notification Guide](https://www.hikvision.com/en/support/developer-platform/isapi/event-notification/) for detailed configuration.

**Endpoint:** `POST /api/v1/access-events/webhook`

### Method 2: ISAPI Polling (Fallback)

The system periodically polls the device for new access records.

- Polling interval: configurable (default: every 60 seconds)
- Uses `ISAPI/AccessControl/AccessRecord/Search` endpoint
- Deduplication via `last_event_id` tracking
- Polling starts automatically on application startup

Both methods can run simultaneously for redundancy.

## Door Unlock Configuration

### Remote Unlock via API

The system can remotely unlock doors using the ISAPI `RemoteControlDoor` endpoint:

```http
PUT /ISAPI/AccessControl/RemoteControl/door/{door_id}
Content-Type: application/xml

<?xml version="1.0" encoding="UTF-8"?>
<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
  <doorNo>1</doorNo>
  <cmd>open</cmd>
</RemoteControlDoor>
```

**Endpoint:** `POST /api/v1/device/unlock/{door_id}`

Default door ID is `1`. The command returns:
- `200 OK` — door unlocked successfully
- `4xx/5xx` — check device connectivity and credentials

### Dashboard Unlock

Authorized users can unlock doors from the dashboard device management panel. Requires ADMIN role.

## Health Monitoring

The system checks device health on startup and periodically:

**Endpoint:** `GET /api/v1/device/health`

Returns:
```json
{
  "online": true,
  "message": "OK",
  "serial": "DS-K1T342MFWX-E1-XXXXXXXXXXXXXX",
  "firmware": "V2.5.0",
  "device_type": "DS-K1T342MFWX-E1"
}
```

## Verification

1. Set device environment variables in `.env`.
2. Restart the application.
3. Check startup logs:
   ```
   Device health at startup: {'online': True, 'message': 'OK'}
   ```
4. If the device is unreachable:
   ```
   Device health at startup: {'online': False, 'message': 'Connection refused'}
   ```
5. Verify via the API:
   ```bash
   curl http://localhost:8000/api/v1/device/health
   ```

## Troubleshooting

| Problem | Likely Cause | Solution |
|---------|-------------|----------|
| `Connection refused` | Device unreachable | Check network connectivity and `DEVICE_HOST` |
| `401 Unauthorized` | Wrong credentials | Verify `DEVICE_USERNAME` and `DEVICE_PASSWORD` |
| `SSL certificate error` | Self-signed cert | Set `DEVICE_USE_HTTPS=false` for testing, or add cert |
| No events received | Webhook not configured | Configure ISAPI event notification on device |
| Events duplicated | Both polling and webhook | This is normal — deduplication handled by system |
| Door unlock fails | Wrong door ID | Try `door_id=1` or check device documentation |

## Related Resources

| Resource | Link |
|----------|------|
| Hikvision Developer Platform | [https://www.hikvision.com/en/support/developer-platform/](https://www.hikvision.com/en/support/developer-platform/) |
| ISAPI Protocol Reference | [https://www.hikvision.com/en/support/developer-platform/isapi/](https://www.hikvision.com/en/support/developer-platform/isapi/) |
| ISAPI Event Notification | [https://www.hikvision.com/en/support/developer-platform/isapi/event-notification/](https://www.hikvision.com/en/support/developer-platform/isapi/event-notification/) |
| DS-K1T342MFWX-E1 Product Page | [https://www.hikvision.com/en/products/access-control-solutions/facial-recognition-terminals/ds-k1t342mfwx-e1/](https://www.hikvision.com/en/products/access-control-solutions/facial-recognition-terminals/ds-k1t342mfwx-e1/) |
| HTTP Digest Authentication (MDN) | [https://developer.mozilla.org/en-US/docs/Web/HTTP/Authentication#digest_authentication](https://developer.mozilla.org/en-US/docs/Web/HTTP/Authentication#digest_authentication) |
| httpx DigestAuth Docs | [https://www.python-httpx.org/api/#digestauth](https://www.python-httpx.org/api/#digestauth) |
