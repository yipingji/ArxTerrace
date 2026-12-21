#!/bin/sh
set -eu
systemctl --user start arxterrace.service
address=http://127.0.0.1:18744/
for i in $(seq 1 30); do
    if curl --noproxy '*' -fsS "$address" >/dev/null 2>&1; then
        for browser in google-chrome chromium chromium-browser; do
            if command -v "$browser" >/dev/null 2>&1; then
                exec "$browser" --app="$address" --class=ArxTerrace
            fi
        done
        exec xdg-open "$address"
    fi
    sleep 0.2
done
echo '服务启动失败，请查看 journalctl --user -u arxterrace.service' >&2
exit 1
