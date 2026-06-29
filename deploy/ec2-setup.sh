#!/usr/bin/env bash
set -euo pipefail

# Hik Access System — AWS EC2 deployment script
# Run on a fresh Ubuntu 22.04+ or Amazon Linux 2023 EC2 instance
# Usage: bash ec2-setup.sh [--domain your-domain.com]

print_banner() {
  echo "╔══════════════════════════════════════════╗"
  echo "║   Hik Access System — EC2 Setup         ║"
  echo "╚══════════════════════════════════════════╝"
  echo ""
}

confirm() {
  read -rp "$1 (y/N) " yn
  case "$yn" in
    [yY]) return 0 ;;
    *) return 1 ;;
  esac
}

detect_ip() {
  PUBLIC_IP=$(curl -s http://checkip.amazonaws.com 2>/dev/null || curl -s https://api.ipify.org 2>/dev/null || echo "")
  if [ -n "$PUBLIC_IP" ]; then
    echo "Detected public IP: $PUBLIC_IP"
  else
    PUBLIC_IP="YOUR_EC2_PUBLIC_IP"
    echo "Could not detect public IP — you'll need to set it manually."
  fi
}

install_docker() {
  echo ">>> Installing Docker..."
  if ! command -v docker &>/dev/null; then
    if [ -f /etc/amazon-linux-release ]; then
      sudo yum install -y docker
      sudo systemctl enable docker
      sudo systemctl start docker
    else
      curl -fsSL https://get.docker.com | sudo sh
    fi
    sudo usermod -aG docker "$USER"
    echo "Docker installed. You may need to re-login for group changes."
  else
    echo "Docker already installed."
  fi

  if ! command -v docker compose &>/dev/null && ! docker compose version &>/dev/null; then
    echo "Installing Docker Compose plugin..."
    sudo apt-get update && sudo apt-get install -y docker-compose-plugin 2>/dev/null || \
    sudo yum install -y docker-compose-plugin 2>/dev/null || \
    echo "WARNING: docker compose not found — try 'pip install docker-compose'"
  fi
}

clone_repo() {
  echo ">>> Cloning repository..."
  if [ -d "hik-access-system-open-source" ]; then
    echo "Directory exists — pulling latest..."
    cd hik-access-system-open-source && git pull && cd ..
  else
    git clone https://github.com/MaythamAlshammasi/hik-access-system-open-source.git
  fi
}

create_env() {
  cd hik-access-system-open-source

  if [ -f .env ]; then
    echo ".env already exists — skipping."
    return
  fi

  cp .env.example .env

  echo ""
  echo "╔══════════════════════════════════════════════╗"
  echo "║   Configure Device Connection               ║"
  echo "║   Enter your Hikvision device details:      ║"
  echo "╚══════════════════════════════════════════════╝"
  echo ""

  read -rp "Device host/IP (e.g., 203.0.113.50 or device.local): " DEVICE_HOST
  read -rp "Device port [80]: " DEVICE_PORT
  DEVICE_PORT=${DEVICE_PORT:-80}
  read -rp "Device username [admin]: " DEVICE_USERNAME
  DEVICE_USERNAME=${DEVICE_USERNAME:-admin}
  read -rsp "Device password: " DEVICE_PASSWORD
  echo ""
  read -rsp "Webhook secret (from router port-forward): " DEVICE_SECRET
  echo ""

  read -rp "Use HTTPS? (y/N): " USE_HTTPS
  if [[ "$USE_HTTPS" =~ ^[yY] ]]; then
    DEVICE_USE_HTTPS="true"
    DEVICE_PORT=${DEVICE_PORT:-443}
  else
    DEVICE_USE_HTTPS="false"
    DEVICE_PORT=${DEVICE_PORT:-80}
  fi

  echo ""
  echo "╔══════════════════════════════════════════════╗"
  echo "║   Admin Account                             ║"
  echo "╚══════════════════════════════════════════════╝"
  echo ""

  read -rsp "Set admin password: " ADMIN_PW
  echo ""
  read -rsp "Repeat password: " ADMIN_PW2
  echo ""
  if [ "$ADMIN_PW" != "$ADMIN_PW2" ]; then
    echo "Passwords don't match — aborting."
    exit 1
  fi

  read -rp "SECRET_KEY (press Enter for random): " SECRET_KEY
  if [ -z "$SECRET_KEY" ]; then
    SECRET_KEY=$(openssl rand -hex 32 2>/dev/null || python3 -c "import secrets; print(secrets.token_hex(32))")
  fi

  POSTGRES_PASSWORD=$(openssl rand -base64 24 2>/dev/null || python3 -c "import secrets; print(secrets.token_urlsafe(24))")

  cat > .env <<ENVEOF
# Database
DATABASE_URL=postgresql+asyncpg://hikaccess:${POSTGRES_PASSWORD}@db:5432/hikaccess
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}

# Security
SECRET_KEY=${SECRET_KEY}
BOOTSTRAP_ADMIN_PASSWORD=${ADMIN_PW}

# Device
DEVICE_HOST=${DEVICE_HOST}
DEVICE_PORT=${DEVICE_PORT}
DEVICE_USERNAME=${DEVICE_USERNAME}
DEVICE_PASSWORD=${DEVICE_PASSWORD}
DEVICE_USE_HTTPS=${DEVICE_USE_HTTPS}
DEVICE_SECRET=${DEVICE_SECRET}

# AI (leave blank to disable)
AI_ENABLED=false
AI_PROVIDER=
OPENROUTER_API_KEY=

# Teams (leave blank to disable)
BOT_ENABLED=false
BOT_APP_ID=
BOT_APP_PASSWORD=
ENVEOF

  echo ".env created."
  cd ..
}

install_systemd() {
  echo ">>> Setting up systemd service for auto-start..."

  sudo tee /etc/systemd/system/hik-access-docker.service > /dev/null <<'SERVICEOF'
[Unit]
Description=Hik Access System Docker Compose
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/root/hik-access-system-open-source
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SERVICEOF

  sudo systemctl daemon-reload
  sudo systemctl enable hik-access-docker.service
  echo "systemd service installed — app will start on boot."
}

start_app() {
  cd hik-access-system-open-source
  echo ">>> Building and starting Docker containers..."
  sudo docker compose up -d --build

  echo "Waiting for app to be ready..."
  for i in {1..30}; do
    if curl -sf http://localhost:8000/ > /dev/null 2>&1; then
      echo ""
      echo ">>> App is ready!"
      break
    fi
    sleep 2
  done
}

show_summary() {
  echo ""
  echo "╔══════════════════════════════════════════════╗"
  echo "║   Deployment Complete                       ║"
  echo "╚══════════════════════════════════════════════╝"
  echo ""
  echo "  Dashboard:  http://${PUBLIC_IP}:8000/dashboard"
  echo "  API:        http://${PUBLIC_IP}:8000/api/v1/auth/login"
  echo "  Webhook:    http://${PUBLIC_IP}:8000/api/v1/access-events/webhook"
  echo ""
  echo "  Configure your Hikvision device webhook to send events to:"
  echo "    http://${PUBLIC_IP}:8000/api/v1/access-events/webhook"
  echo ""
  echo "  Login with:"
  echo "    Username: admin"
  echo "    Password: <what you set during setup>"
  echo ""
  echo "  To view logs:  sudo docker compose logs -f"
  echo "  To stop:       sudo docker compose down"
  echo "  To restart:    sudo docker compose restart"
  echo ""
}

echo ""
print_banner

detect_ip

if confirm "Install Docker?"; then
  install_docker
fi

if confirm "Clone/update repository?"; then
  clone_repo
fi

if confirm "Configure .env file?"; then
  create_env
fi

if confirm "Set up auto-start on boot?"; then
  install_systemd
fi

if confirm "Start the application now?"; then
  start_app
fi

show_summary

echo ""
echo "IMPORTANT: Open these ports in your EC2 Security Group:"
echo "  8000 — Dashboard & API"
echo "  80   — Webhook (if using HTTP)"
echo "  443  — Webhook (if using HTTPS)"
echo ""
echo "Make sure your router is configured to forward a port to"
echo "the Hikvision device so the app can connect to it."
echo ""
