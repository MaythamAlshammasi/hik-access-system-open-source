# Teams Bot Deployment Guide

## Architecture

```
Teams Client → Azure Bot Service → Your Server (POST /api/messages)
                                           ↓
                                    Bot Handler (router.py)
                                           ↓
                                  ┌─ attendance_service
                                  ├─ access_event_service
                                  ├─ employee_service
                                  └─ health_service
                                           ↓
                                  PostgreSQL (attendance, employees, events)
```

- The bot runs as part of the existing FastAPI app — no separate service
- Azure Bot Service relays messages between Teams and your endpoint (no botbuilder SDK needed)
- Your server must be publicly accessible — use ngrok for local development behind Docker

## Prerequisites

1. **Azure subscription** (free tier works) — [portal.azure.com](https://portal.azure.com)
2. **Bot Framework Registration** in Azure Portal (free F0 tier)
3. **Microsoft App ID and password** (generated during registration)
4. **ngrok** for local testing — [ngrok.com/download](https://ngrok.com/download)
5. **Teams desktop client** (not web — full sideloading support)

---

## Step 1: Register Bot in Azure

1. Go to [Azure Portal](https://portal.azure.com) → **Create a resource** → search "Azure Bot"
2. Click **Create** → fill in:
   - **Bot handle**: `hik-access-bot` (choose any unique name)
   - **Subscription**: your Azure subscription
   - **Resource group**: create new or use existing
   - **Pricing tier**: Free (F0) — 10,000 messages/month, enough for testing
   - **Microsoft App ID**: select **"Create new Microsoft App ID"**
3. Click **Review + create** → **Create**
4. After deployment, go to the resource → **Configuration** → **Microsoft App ID** section
5. Click **"Manage"** next to the App ID (opens Azure AD App Registrations)
6. Go to **Certificates & secrets** → **Client secrets** → **New client secret**
   - Description: `hik-access-bot-secret`
   - Expires: 180 days or 1 year
   - **Copy the secret value immediately** — you won't see it again
7. Go back to the Azure Bot resource → note the **Microsoft App ID** (a UUID)

> Save these three values securely:
> - **Microsoft App ID**: `11111111-2222-3333-4444-555555555555`
> - **Client secret**: the value you just created
> - **Bot name**: `hik-access-bot`

---

## Step 2: Configure Your Server

### Set environment variables

Add to your `.env` file:

```ini
BOT_ENABLED=true
BOT_APP_ID=11111111-2222-3333-4444-555555555555
BOT_APP_PASSWORD=your-client-secret-here
BOT_SERVICE_URL=https://smba.trafficmanager.net/teams
```

Or override via Docker Compose (already configured in `docker-compose.yml` under the `app` service).

### Verify the config

The bot checks `BOT_ENABLED` on startup — the log shows:

```
Teams bot is ENABLED at POST /api/messages (App ID: 11111111-...)
```

If `BOT_ENABLED` is `false`, the endpoint returns 404.

---

## Step 3: Expose Your Server with ngrok

For Local Testing Only — Skip this step if deployed to a public server.

### 3a. Start ngrok

```bash
# Windows (PowerShell)
ngrok http 8000 --host-header=localhost:8000
```

After starting, ngrok shows a forwarding URL:

```
Forwarding  https://abcd1234.ngrok-free.app -> http://localhost:8000
```

> **ngrok v3+ uses `ngrok-free.app` domain by default. Keep the URL — you'll need it.**

### 3b. Test from the internet

```bash
curl https://abcd1234.ngrok-free.app/
```

Expected: `{"message":"Hik Access System API","version":"1.0.0"}`

### 3c. Verify the bot endpoint works

```bash
curl -X POST https://abcd1234.ngrok-free.app/api/messages -H "Content-Type: application/json" -d "{\"type\":\"message\",\"text\":\"help\",\"from\":{\"id\":\"tester\"},\"recipient\":{\"id\":\"bot\"},\"conversation\":{\"id\":\"conv1\"}}"
```

You should get back an Adaptive Card response. If you get `404`, check `BOT_ENABLED=true`.

---

## Step 4: Configure Bot Endpoint in Azure

1. Go to your Azure Bot resource in [Azure Portal](https://portal.azure.com)
2. **Settings** → **Configuration**
3. **Messaging endpoint**: enter your ngrok URL + `/api/messages`
   ```
   https://abcd1234.ngrok-free.app/api/messages
   ```
4. Click **Save**
5. While here, verify the bot profile:
   - **Display name**: `Hik Access Bot`
   - **Description**: helpful description
   - **Icon**: upload a bot icon if desired (not the same as the Teams app icon)

### Verify the connection

In the Azure Bot resource → **Test in Web Chat** (left sidebar):
- Type "help" → you should get an Adaptive Card response
- If you get "Bot is not enabled" → check your `.env`

---

## Step 5: Create Teams App Package

### 5a. Generate Icon Files

Two PNG icons are required. If you don't have design tools, use ImageMagick or any image editor:

```powershell
# Using ImageMagick (install via `winget install ImageMagick`)
magick convert -size 192x192 xc:"#004080" -fill white -gravity center -pointsize 80 -annotate 0 "HK" app/teams_bot/color.png
magick convert -size 32x32 xc:transparent -fill "#004080" -gravity center -pointsize 20 -annotate 0 "HK" app/teams_bot/outline.png
```

Or use an online icon generator at https://microsoft.github.io/botframework-solutions/assistant/icons

Requirements:
- **color.png**: 192×192 px, colored background, no transparency
- **outline.png**: 32×32 px, transparent background, single-color outline

The bot manifest already references these files as `color.png` and `outline.png` in the same directory.

### 5b. Edit the Manifest

Open `app/teams_bot/manifest.json` and replace **both** placeholders with your Microsoft App ID:

```json
{
  "id": "11111111-2222-3333-4444-555555555555",
  ...
  "bots": [{
    "botId": "11111111-2222-3333-4444-555555555555",
    ...
  }]
}
```

Update the `developer` URLs if you have custom values:
- `websiteUrl`: your company website
- `privacyUrl`: privacy policy URL (required for publishing, optional for sideloading)
- `termsOfUseUrl`: terms of use URL

### 5c. Package the App

Create a ZIP archive containing the three files:

```powershell
cd app/teams_bot
Compress-Archive -Path manifest.json, color.png, outline.png -DestinationPath ..\..\HikAccessBot.zip
```

> The ZIP structure should be flat (no subdirectories), containing exactly 3 files.
> Name the ZIP anything you like — the manifest `id` is the unique identifier.

---

## Step 6: Sideload into Microsoft Teams

### 6a. Enable Custom App Uploading

If this is your first time sideloading:

1. Open **Teams admin center** (admin.teams.microsoft.com) or ask your admin
2. Go to **Teams apps** → **Setup policies** → **Global (org-wide default)**
3. Ensure **Upload custom apps** is turned **On**
4. May take up to 24 hours to apply

For teams where you're not the admin, or to bypass this delay:

1. Open **Teams desktop client**
2. Click your profile picture → **Settings** → **General** → enable **"Enable sideloading of user-requested apps"**
3. Restart Teams

### 6b. Upload the App

1. **Teams desktop client** (recommended — web client may not support sideloading)
2. Left sidebar → **Apps** (ellipsis menu → "Apps" or the `...` icon)
3. **Manage your apps** → **Upload an app** → **Upload a custom app**
4. Select the `HikAccessBot.zip` file you created in Step 5c
5. The app appears in the list. Click **Add** to install it:

   - **Add to a chat**: Search for "Hik Access Bot" in the "To" field of a new chat
   - **Add to a team**: Select the team → click the `...` menu → **Apps** → **Hik Access Bot**

6. Start a chat with the bot and type `help`

### 6c. Verify in Teams

| Action | Expected Result |
|--------|----------------|
| Chat starts with bot | Bot sends a welcome card with the help command list |
| Type `help` | Adaptive Card with all commands listed |
| Type `health` | Device online/offline status card |
| Type `attendance` | Today's attendance summary (or "No records" card) |
| Type `employee YourName` | Employee details card |

> If the bot doesn't respond, check:
> 1. Server logs — has it received the activity?
> 2. ngrok tunnel — is it still running?
> 3. Azure Bot messaging endpoint — does it point to your current ngrok URL?
> 4. JWT validation — if the bot returns 401, check `BOT_APP_ID` matches the Azure registration

---

## Step 7: Production Deployment

For production (non-ngrok), deploy the Docker stack to a public server:

```bash
# On a cloud VM with a public IP / domain
docker compose up -d
```

Set the Azure Bot messaging endpoint to:
```
https://your-domain.com/api/messages
```

Ensure HTTPS is configured (reverse proxy like nginx + Let's Encrypt).

---

## Available Commands

| Command | Description |
|---------|-------------|
| `help` or `?` | Show this card with available commands |
| `attendance` | Today's attendance summary |
| `attendance 2026-06-19` | Attendance for a specific date |
| `attendance John` | 30-day attendance history for employee John |
| `attendance EMP001` | 30-day attendance for employee #EMP001 |
| `access` | Last 10 access events today |
| `access 2026-06-19` | Access events for a specific date |
| `access -n 20` | Last 20 access events |
| `employee John` | Employee details and contact info |
| `late` | Today's late arrivals |
| `late 2026-06-19` | Late arrivals for a specific date |
| `health` | Device health and connectivity status |

---

## Security

| Layer | Mechanism |
|-------|-----------|
| Bot-to-App | JWT signed with Bot Framework public keys, validated via OpenID Connect |
| App-to-Bot-Framework | OAuth2 client credentials (client_credentials grant) |
| App-to-PostgreSQL | Internal — no network exposure |
| Endpoint access | Returns 404 when `BOT_ENABLED=false` |
| Secrets | `BOT_APP_PASSWORD` stored in `.env` only, never logged |

### How JWT validation works

1. Azure Bot Service signs outgoing requests with a JWT using Bot Framework's RS256 keys
2. `router.py` fetches the OpenID configuration from `api.botframework.com`
3. The JWT is validated against the published JWKS (key ID match + signature verify)
4. The `appid` claim must match `BOT_APP_ID` (ensures only your bot's traffic is accepted)
5. If `BOT_APP_ID` is empty (dev mode), validation is skipped

---

## Troubleshooting

### Bot responds with "Bot is not enabled"
```
Check BOT_ENABLED=true in .env or environment variables
```

### 401 Unauthorized from Azure Bot
```
Verify BOT_APP_ID and BOT_APP_PASSWORD match the Azure Bot registration exactly
```

### No response in Teams (200 OK but no card)
```
1. Check server logs — look for "Received Teams activity" messages
2. Check if the bot handler threw an unhandled exception
3. Verify the ngrok tunnel is still running and the URL matches the Azure Bot endpoint
4. Check if `async_session_factory` can connect to PostgreSQL
```

### "Cannot reach your bot" in Azure Web Chat
```
1. Ngrok tunnel may have expired — restart it
2. Free ngrok sessions time out after 2 hours — upgrade to paid or restart
3. Check firewall: port 8000 must be accessible internally
```

### Adaptive Card doesn't render in Teams
```
Our cards use v1.2, which Teams supports fully. If rendering fails:
1. Check for special characters in text fields (emojis, Unicode arrows →)
2. Ensure the $schema field is present in the card
3. Teams mobile may have different renderer — test on desktop first
```

### Welcome message not sent when bot is added
```
Check server logs for "Failed to send welcome via connector"
- This requires BOT_APP_ID and BOT_APP_PASSWORD to be valid
- The connector API needs the OAuth token to be acquired successfully
```

### "Employee not found"
```
The bot searches by employee_number (case-insensitive) or partial full_name match.
Verify employee records exist in the system via the dashboard.
```
