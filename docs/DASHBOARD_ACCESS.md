# Dashboard Access Guide

The Hik Access dashboard uses JWT Bearer token authentication. Dashboard pages are server-rendered HTML (not SPAs), so you need to send the `Authorization: Bearer <token>` header with every page request.

## Recommended: ModHeader Browser Extension

[ModHeader](https://modheader.com/) lets you add custom HTTP headers to every request made from your browser.

### Step 1 — Get a Token

```powershell
curl.exe -X POST http://localhost:8000/api/v1/auth/login ^
  -H "Content-Type: application/json" ^
  -d "{\"username\":\"admin\",\"password\":\"admin\"}"
```

Or use Swagger UI at `http://localhost:8000/docs`:
1. Expand `POST /api/v1/auth/login`
2. Click **Try it out**
3. Send `{"username": "admin", "password": "admin"}`
4. Copy the `access_token` from the response

### Step 2 — Install & Configure ModHeader

1. Install [ModHeader](https://modheader.com/) for Chrome/Edge/Firefox
2. Open the extension (click the puzzle icon in the toolbar)
3. Under **Request headers**, add:
   - Name: `Authorization`
   - Value: `Bearer <paste-your-token-here>`
4. Toggle the extension **ON**

### Step 3 — Open Dashboard Pages

| Page | URL |
|------|-----|
| Dashboard | `http://localhost:8000/dashboard` |
| Employees | `http://localhost:8000/employees` |
| Attendance | `http://localhost:8000/attendance` |
| Reports | `http://localhost:8000/reports` |
| Holidays | `http://localhost:8000/holidays` |
| Audit Logs | `http://localhost:8000/audit-logs` (ADMIN only) |

All pages open in the normal browser tab. The extension injects the token automatically.

### Step 4 — Create Demo Data

Once logged in, open the New Employee form:
`http://localhost:8000/employees/new`

Fill in the fields and submit. The page redirects back to the employee list.

### Alternative: PowerShell Quick Links

```powershell
# Save dashboard to a local HTML file and open it
$token = "eyJ..."  # paste your token here
$headers = @{Authorization = "Bearer $token"}
$pages = @("dashboard", "employees", "attendance", "reports", "holidays", "audit-logs")
foreach ($page in $pages) {
    $html = Invoke-WebRequest -Uri "http://localhost:8000/$page" -Headers $headers
    $html.Content | Out-File "$page.html"
    Start-Process "$page.html"
}
```

### Why Not Cookie/Session Auth?

The system uses stateless JWT Bearer tokens for API-first authentication. This is a deliberate architectural choice — the same token authenticates both the API and dashboard pages. Switching to cookie-based sessions would require a different authentication architecture.
