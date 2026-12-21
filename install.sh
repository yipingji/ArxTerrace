#!/bin/sh
set -eu
cd "$(dirname "$0")"
project=$(pwd -P)
mkdir -p "$HOME/.config/systemd/user" "$HOME/.local/share/applications"
cat > "$HOME/.config/systemd/user/arxterrace.service" <<UNIT
[Unit]
Description=ArxTerrace literature library
[Service]
Type=simple
WorkingDirectory=$project
ExecStart=/usr/bin/python3 "$project/app.py"
Environment=PATH=$HOME/.local/bin:/usr/lib/chatgpt/resources:/usr/local/bin:/usr/bin:/bin
EnvironmentFile=-%h/.config/arxterrace.env
UMask=0077
Restart=on-failure
RestartSec=5
[Install]
WantedBy=default.target
UNIT
cat > "$HOME/.local/share/applications/arxterrace.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=ArxTerrace 文献库
Comment=搜索和整理研究论文
Exec="$project/launch.sh"
Icon=$project/logo.svg
Terminal=false
StartupWMClass=ArxTerrace
Categories=Science;
Keywords=paper;reading;文献;论文;
ENTRY
systemctl --user daemon-reload
systemctl --user enable arxterrace.service
systemctl --user restart arxterrace.service
