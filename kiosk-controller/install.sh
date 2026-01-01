#!/bin/bash
set -e

echo "Installing Kiosk PC Components..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
   echo "Please run as root (sudo)"
   exit 1
fi

# Install system dependencies
echo "Installing system dependencies..."
apt-get update
apt-get install -y python3.11 python3.11-venv python3-pip \
    cups printer-driver-all \
    sane sane-utils \
    chromium-browser \
    nodejs npm

# Create kiosk user
echo "Creating kiosk user..."
useradd -m -s /bin/bash kiosk || true
usermod -aG lpadmin kiosk  # For CUPS access

# Install kiosk controller
echo "Installing kiosk controller..."
mkdir -p /opt/kiosk-controller
cp -r ../kiosk-controller/* /opt/kiosk-controller/
chown -R kiosk:kiosk /opt/kiosk-controller

# Setup Python virtual environment
sudo -u kiosk python3.11 -m venv /opt/kiosk-controller/venv
sudo -u kiosk /opt/kiosk-controller/venv/bin/pip install -r /opt/kiosk-controller/requirements.txt

# Install systemd services
echo "Installing systemd services..."
cp /opt/kiosk-controller/systemd/kiosk-controller.service /etc/systemd/system/
cp /opt/kiosk-controller/systemd/kiosk-ui.service /etc/systemd/system/

# Enable services
systemctl daemon-reload
systemctl enable kiosk-controller.service
systemctl enable kiosk-ui.service

# Configure auto-login
echo "Configuring auto-login..."
mkdir -p /etc/systemd/system/getty@tty1.service.d/
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf <<EOF
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin kiosk --noclear %I \$TERM
EOF

# Configure X auto-start
sudo -u kiosk mkdir -p /home/kiosk/.config/autostart

echo "Installation complete!"
echo ""
echo "Next steps:"
echo "1. Configure environment: cp /opt/kiosk-controller/env.example /opt/kiosk-controller/.env"
echo "2. Edit .env with your BACKEND_URL, KIOSK_ID, and KIOSK_TOKEN"
echo "3. Start services: systemctl start kiosk-controller kiosk-ui"
echo "4. Reboot for auto-login to take effect"

