# Microsoft Teams Bot Setup

This guide covers setting up the Microsoft Teams bot integration for the Hik Access System.

## Prerequisites

- **Azure subscription** ([free tier](https://azure.microsoft.com/free/) works)
- **Microsoft Teams desktop client** (recommended for sideloading)
- **ngrok** ([download](https://ngrok.com/download)) for local development tunnel
- **Python 3.11+** ([download](https://www.python.org/downloads/)) for generating icons (optional)

## Step 1: Register an Azure Bot

1. Go to [Azure Portal](https://portal.azure.com) → **Create a resource** → search for **Azure Bot**.
   - Direct link: [Create Azure Bot](https://portal.azure.com/#create/Microsoft.AzureBot)
2. Click **Create** and fill in:
   - **Bot handle**: `hik-access-bot` (or any unique name)
   - **Subscription**: Your Azure subscription
   - **Resource group**: Create new or use existing
   - **Pricing tier**: Free (F0) — 10,000 messages/month
   - **Microsoft App ID**: Select **"Create new Microsoft App ID"**
3. Click **Review + create** → **Create**.
4. After deployment, go to the bot resource → **Configuration**.
5. Next to **Microsoft App ID**, click **"Manage"** (opens Azure AD App Registrations).
   - Direct link: [App Registrations](https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade)
6. Go to **Certificates & secrets** → **Client secrets** → **New client secret**.
   - Description: `hik-access-bot-secret`
   - Expires: 180 days or 1 year
   - **Copy the secret value immediately**.
7. Note the **Microsoft App ID** (a UUID) from the Azure Bot resource overview.

### Required values

```
Microsoft App ID: 11111111-2222-3333-4444-555555555555
Client secret:    (the secret value you created)
Bot name:         hik-access-bot
```

## Step 2: Local Development with ngrok

### 2a. Start the Application

```bash
docker compose up --build
# or manually: uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 2b. Start ngrok

> **Download ngrok**: [https://ngrok.com/download](https://ngrok.com/download) | **Docs**: [https://ngrok.com/docs](https://ngrok.com/docs)

```bash
ngrok http 8000 --host-header=localhost:8000
```

ngrok provides a forwarding URL like `https://abcd1234.ngrok-free.app`.
> Free ngrok sessions expire after 2 hours. Restart or upgrade to a [paid plan](https://ngrok.com/pricing) for production.

### 2c. Verify ngrok

```bash
curl https://abcd1234.ngrok-free.app/
# Expected: {"message":"Hik Access System API","version":"1.0.0"}
```

### 2d. Check Bot Endpoint

```bash
curl -X POST https://abcd1234.ngrok-free.app/api/messages \
  -H "Content-Type: application/json" \
  -d "{\"type\":\"message\",\"text\":\"help\",\"from\":{\"id\":\"tester\"},\"recipient\":{\"id\":\"bot\"},\"conversation\":{\"id\":\"conv1\"}}"
```

## Step 3: Configure Bot Endpoint in Azure

1. Go to your Azure Bot resource → **Settings** → **Configuration**.
2. Set **Messaging endpoint** to your ngrok URL + `/api/messages`:
   ```
   https://abcd1234.ngrok-free.app/api/messages
   ```
3. Click **Save**.
4. Configure the bot profile:
   - **Display name**: `Hik Access Bot`
   - **Description**: A helpful description
   - **Icon**: Upload if desired (not required for testing)

### Verify Connectivity

In Azure Portal, go to your bot resource → **Test in Web Chat** (left sidebar).
Type `help` — you should receive an Adaptive Card response.

## Step 4: Configure Environment Variables

Add to your `.env` file:

```ini
BOT_ENABLED=true
BOT_APP_ID=11111111-2222-3333-4444-555555555555
BOT_APP_PASSWORD=your-client-secret-here
BOT_SERVICE_URL=https://smba.trafficmanager.net/teams
```

The Docker Compose file already has `BOT_ENABLED=true` and `BOT_SERVICE_URL` configured. You only need to set `BOT_APP_ID` and `BOT_APP_PASSWORD`.

## Step 5: Create the Teams App Package

### 5a. Generate Icon Files

Two PNG icons are required:
- **color.png**: 192×192 px, colored background, no transparency
- **outline.png**: 32×32 px, transparent background, single-color outline

Pre-existing icon files are in `app/teams_bot/`. To generate them:

> **ImageMagick** ([download](https://imagemagick.org/script/download.php)) is required for icon generation.

```powershell
# Using ImageMagick
magick convert -size 192x192 xc:"#004080" -fill white -gravity center -pointsize 80 -annotate 0 "HK" app/teams_bot/color.png
magick convert -size 32x32 xc:transparent -fill "#004080" -gravity center -pointsize 20 -annotate 0 "HK" app/teams_bot/outline.png
```

> **Alternative (no ImageMagick):** Use [Teams App Icon Generator](https://github.com/OfficeDev/microsoft-teams-app-icon-generator) or any image editor to create the PNG files.

### 5b. Edit the Manifest

> **Manifest schema reference**: [https://learn.microsoft.com/en-us/microsoftteams/platform/resources/schema/manifest-schema](https://learn.microsoft.com/en-us/microsoftteams/platform/resources/schema/manifest-schema)

Open `app/teams_bot/manifest.json` and update:

```json
{
  "id": "11111111-2222-3333-4444-555555555555",
  "bots": [{
    "botId": "11111111-2222-3333-4444-555555555555"
  }]
}
```

Replace both placeholder UUIDs with your Microsoft App ID.

### 5c. Package the App

```powershell
cd app/teams_bot
Compress-Archive -Path manifest.json, color.png, outline.png -DestinationPath ..\..\HikAccessBot.zip
```

The ZIP must contain exactly 3 files at the root level (no subdirectories).

## Step 6: Sideload into Teams

### 6a. Enable Custom App Uploading

In Teams admin center or via desktop client settings:
- **Teams admin center**: [https://admin.teams.microsoft.com/](https://admin.teams.microsoft.com/) → **Teams apps** → **Setup policies** → Enable "Upload custom apps"
- **Teams Developer Portal**: [https://dev.teams.microsoft.com/](https://dev.teams.microsoft.com/)
- **Desktop client**: Settings → General → Enable "Sideloading of user-requested apps"

### 6b. Upload the App

1. Open **Teams desktop client**.
2. Left sidebar → **Apps** → **Manage your apps** → **Upload an app** → **Upload a custom app**.
3. Select the `HikAccessBot.zip` file.
4. Click **Add** to install.
5. Start a chat with the bot and type `help`.

### 6c. Verify Commands

| Command | Expected Result |
|---------|----------------|
| `help` | Adaptive Card with all commands |
| `health` | Device online/offline status |
| `attendance` | Today's attendance summary |
| `late` | Today's late arrivals |
| `employee John` | Employee details card |
| `access` | Last 10 access events |

## Available Bot Commands

| Command | Description |
|---------|-------------|
| `help` or `?` | Show help card with available commands |
| `attendance` | Today's attendance summary |
| `attendance YYYY-MM-DD` | Attendance for a specific date |
| `attendance John` | 30-day attendance history for employee |
| `access` | Last 10 access events today |
| `access YYYY-MM-DD` | Access events for a date |
| `access -n 20` | Last 20 access events |
| `employee John` | Employee details and contact info |
| `late` | Today's late arrivals |
| `late YYYY-MM-DD` | Late arrivals for a date |
| `health` | Device health and connectivity status |

## Production Deployment

For production, deploy behind a public HTTPS endpoint:

```bash
docker compose up -d
```

Set the Azure Bot messaging endpoint to:
```
https://your-domain.com/api/messages
```

Use a reverse proxy ([nginx](https://nginx.org/) + [Let's Encrypt](https://letsencrypt.org/)) for HTTPS termination.

## Related Resources

| Resource | Link |
|----------|------|
| Bot Framework SDK | [https://learn.microsoft.com/en-us/azure/bot-service/](https://learn.microsoft.com/en-us/azure/bot-service/) |
| Teams App Manifest Schema | [https://learn.microsoft.com/en-us/microsoftteams/platform/resources/schema/manifest-schema](https://learn.microsoft.com/en-us/microsoftteams/platform/resources/schema/manifest-schema) |
| Teams Developer Portal | [https://dev.teams.microsoft.com/](https://dev.teams.microsoft.com/) |
| Azure Bot Pricing | [https://azure.microsoft.com/en-us/pricing/details/bot-service/](https://azure.microsoft.com/en-us/pricing/details/bot-service/) |
| ngrok Documentation | [https://ngrok.com/docs](https://ngrok.com/docs) |
| Adaptive Cards | [https://adaptivecards.io/](https://adaptivecards.io/) |
| Adaptive Cards Designer | [https://adaptivecards.io/designer/](https://adaptivecards.io/designer/) |
| Bot Framework Emulator | [https://github.com/microsoft/BotFramework-Emulator/releases](https://github.com/microsoft/BotFramework-Emulator/releases) |

## Troubleshooting

### Bot responds "Bot is not enabled"
Ensure `BOT_ENABLED=true` in `.env` or environment variables.

### 401 Unauthorized from Azure
Verify `BOT_APP_ID` and `BOT_APP_PASSWORD` match the Azure Bot registration exactly.

### No response in Teams (200 OK but no card)
Check server logs for unhandled exceptions. Verify ngrok is running and the Azure Bot endpoint URL matches.

### "Cannot reach your bot" in Azure Web Chat
Free ngrok sessions time out after 2 hours. Restart ngrok or upgrade to a paid plan.

### Adaptive Card doesn't render
Our cards use v1.2 (fully supported by Teams). Check for special characters in text fields. Test on desktop before mobile.

### Welcome message not sent
Requires valid `BOT_APP_ID` and `BOT_APP_PASSWORD` for the connector API. Check server logs for "Failed to send welcome via connector".

### "Employee not found"
The bot searches by `employee_number` (case-insensitive) or partial `full_name`. Verify employee records exist in the system.
