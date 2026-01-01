# WhatsApp Print Kiosk - Deployment Guide

## Overview

This guide covers deploying the WhatsApp Print Kiosk system in production.

## System Requirements

### Cloud Backend Server
- Ubuntu 20.04+ or Debian 11+
- 2+ CPU cores
- 4GB+ RAM
- 20GB+ storage
- Public IP address with open ports 80/443

### Kiosk PC
- Ubuntu 20.04+ or Debian 11+
- 4GB+ RAM
- Network printer (CUPS compatible)
- Network scanner (SANE compatible, AirScan/WSD preferred)
- Display for touch interface

## Part 1: Cloud Backend Deployment

### 1.1 Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install dependencies
sudo apt install -y postgresql redis-server nginx certbot python3-certbot-nginx
```

### 1.2 Database Setup

```bash
# Create database and user
sudo -u postgres psql <<EOF
CREATE USER kiosk_user WITH PASSWORD 'your_secure_password';
CREATE DATABASE kiosk_db OWNER kiosk_user;
GRANT ALL PRIVILEGES ON DATABASE kiosk_db TO kiosk_user;
EOF
```

### 1.3 Backend Installation

```bash
# Clone repository
cd /opt
git clone <your-repo> whatsapp-kiosk
cd whatsapp-kiosk/backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure environment
cp env.example .env
nano .env  # Edit with your settings
```

### 1.4 Run Migrations

```bash
source venv/bin/activate
alembic upgrade head
```

### 1.5 Configure Redis for AOF Persistence

```bash
sudo nano /etc/redis/redis.conf

# Add/modify:
appendonly yes
appendfsync everysec

sudo systemctl restart redis
```

### 1.6 Create Systemd Service

```bash
sudo nano /etc/systemd/system/kiosk-backend.service
```

Content:
```ini
[Unit]
Description=WhatsApp Kiosk Backend
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/whatsapp-kiosk/backend
Environment="PATH=/opt/whatsapp-kiosk/backend/venv/bin"
ExecStart=/opt/whatsapp-kiosk/backend/venv/bin/gunicorn app.main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 127.0.0.1:8000
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable kiosk-backend
sudo systemctl start kiosk-backend
```

### 1.7 Configure Nginx

```bash
sudo nano /etc/nginx/sites-available/kiosk
```

Content:
```nginx
server {
    listen 80;
    server_name api.yourdomain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/kiosk /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

# Get SSL certificate
sudo certbot --nginx -d api.yourdomain.com
```

### 1.8 S3/MinIO Setup

For production, use AWS S3. For self-hosted:

```bash
docker run -d \
  --name minio \
  -p 9000:9000 \
  -p 9001:9001 \
  -v /data/minio:/data \
  -e "MINIO_ROOT_USER=admin" \
  -e "MINIO_ROOT_PASSWORD=your_secure_password" \
  minio/minio server /data --console-address ":9001"
```

### 1.9 WhatsApp Integration (Twilio)

1. Sign up for Twilio account
2. Enable WhatsApp sandbox or get approved sender
3. Configure webhook URL: `https://api.yourdomain.com/whatsapp/webhook`
4. Add credentials to `.env`:
```
TWILIO_ACCOUNT_SID=your_sid
TWILIO_AUTH_TOKEN=your_token
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
```

## Part 2: Kiosk PC Deployment

### 2.1 Run Installation Script

```bash
cd kiosk-controller
sudo ./install.sh
```

### 2.2 Configure Environment

```bash
sudo nano /opt/kiosk-controller/.env
```

Set:
```
BACKEND_URL=https://api.yourdomain.com
KIOSK_ID=kiosk_location_001
KIOSK_TOKEN=<token_from_backend>
PRINT_MODE=cups
SCAN_MODE=sane
PRINTER_NAME=HP_LaserJet
SCANNER_DEVICE=airscan:escl:HP:http://192.168.1.100/eSCL/
```

### 2.3 Build and Deploy UI

```bash
cd kiosk-ui
npm install
npm run build

sudo mkdir -p /opt/kiosk-ui
sudo cp -r build/* /opt/kiosk-ui/
sudo chown -R kiosk:kiosk /opt/kiosk-ui

# Install serve
sudo npm install -g serve

# Create UI service
sudo nano /etc/systemd/system/kiosk-ui-server.service
```

Content:
```ini
[Unit]
Description=Kiosk UI Server
After=network.target

[Service]
Type=simple
User=kiosk
WorkingDirectory=/opt/kiosk-ui
ExecStart=/usr/local/bin/serve -s . -l 3000
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable kiosk-ui-server
sudo systemctl start kiosk-ui-server
```

### 2.4 Start Services

```bash
sudo systemctl start kiosk-controller
sudo systemctl start kiosk-ui-server
sudo systemctl start kiosk-ui  # Chromium kiosk mode
```

### 2.5 Configure Printer

```bash
# Add printer via CUPS
sudo lpadmin -p HP_LaserJet -E -v ipp://192.168.1.100/ipp/print -m everywhere

# Set as default
sudo lpadmin -d HP_LaserJet

# Test print
echo "Test" | lp
```

### 2.6 Configure Scanner

```bash
# List available scanners
scanimage -L

# Test scan
scanimage --format=tiff > test.tiff
```

## Part 3: Generate Kiosk Token

On the backend server:

```python
# Run Python shell
cd /opt/whatsapp-kiosk/backend
source venv/bin/activate
python

# In Python:
from app.core.security import security_service
from datetime import timedelta

token = security_service.create_kiosk_token("kiosk_location_001", timedelta(days=365))
print(f"Kiosk Token: {token}")
```

Copy this token to kiosk `.env` file.

## Verification

1. Check backend: `curl https://api.yourdomain.com/health`
2. Check controller: `curl http://localhost:7777/health`
3. Check UI: Open Chromium to `http://localhost:3000`

## Troubleshooting

### Backend not starting
```bash
sudo journalctl -u kiosk-backend -f
```

### Controller not connecting
```bash
sudo journalctl -u kiosk-controller -f
```

### Printer issues
```bash
lpstat -t
sudo systemctl status cups
```

### Scanner issues
```bash
scanimage -L
sane-find-scanner
```

## Security Checklist

- [ ] Change all default passwords
- [ ] Configure firewall (ufw)
- [ ] Enable SSL/TLS
- [ ] Restrict SSH access
- [ ] Regular security updates
- [ ] Monitor logs
- [ ] Backup database regularly

## Monitoring

Set up monitoring for:
- Backend uptime
- Database connections
- Redis memory usage
- Kiosk heartbeats
- Print/scan success rates

