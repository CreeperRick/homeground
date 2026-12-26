#!/usr/bin/env bash
set -e
cd "$(dirname "$(readlink -f "$0")")"
sudo apt update && sudo apt install -y python3-venv curl
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:3b
[ -f .env ] || cp .env.example .env
chmod 600 .env
sudo tee /etc/systemd/system/homeground-bot.service >/dev/null <<UNIT
[Unit]
Description=Home Ground mod bot
After=network-online.target ollama.service
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$PWD
EnvironmentFile=$PWD/.env
Environment=PYTHONUNBUFFERED=1
ExecStart="$PWD/venv/bin/python" "$PWD/bot.py"
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable homeground-bot
echo "Now edit .env, then: sudo systemctl start homeground-bot"
