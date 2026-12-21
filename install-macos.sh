#!/bin/sh
# macOS counterpart of install.sh: a per-user launchd agent plus an app in ~/Applications.
#   ./install-macos.sh               install, start now and at every login
#   ./install-macos.sh --no-start    write the files only
#   ./install-macos.sh --uninstall   stop and remove the agent and app; the library is kept
set -eu
die() {
    echo "$1" >&2
    exit 1
}

[ "$(uname -s)" = Darwin ] || die '此脚本仅用于 macOS，Linux 请运行 ./install.sh。'
CDPATH='' cd "$(dirname "$0")"
project=$(pwd -P)
label=io.github.arxterrace
agent="$HOME/Library/LaunchAgents/$label.plist"
app="$HOME/Applications/ArxTerrace.app"
domain="gui/$(id -u)"
start=1

case "${1:-}" in
    --uninstall)
        launchctl bootout "$domain/$label" 2>/dev/null || true
        rm -f "$agent"
        rm -rf "$app"
        echo '已停止并移除 ArxTerrace 服务和应用入口，文献数据目录保持不变。'
        exit 0 ;;
    --no-start) start=0 ;;
    '') ;;
    *) die "未知参数：$1" ;;
esac

python=$(command -v python3) || die '需要 Python 3.9 或更高版本。'
"$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || die '需要 Python 3.9 或更高版本。'
xml() {
    printf '%s' "$1" | sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g'
}

# Optional settings such as ARXTERRACE_PORT or ARXTERRACE_DATA_DIR, one KEY=value per line.
envfile='$HOME/.config/arxterrace.env'
run="set -a; [ -f \"$envfile\" ] && . \"$envfile\"; set +a; exec \"\$0\" \"\$1\""
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs" "$HOME/Applications"
cat > "$agent" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>$label</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/sh</string><string>-c</string><string>$(xml "$run")</string>
        <string>$(xml "$python")</string><string>$(xml "$project/app.py")</string>
    </array>
    <key>WorkingDirectory</key><string>$(xml "$project")</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key><string>$(xml "$HOME/.local/bin"):/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
    <key>Umask</key><integer>63</integer>
    <key>RunAtLoad</key><true/>
    <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
    <key>ThrottleInterval</key><integer>5</integer>
    <key>StandardOutPath</key><string>$(xml "$HOME/Library/Logs/ArxTerrace.log")</string>
    <key>StandardErrorPath</key><string>$(xml "$HOME/Library/Logs/ArxTerrace.log")</string>
</dict>
</plist>
PLIST
plutil -lint -s "$agent" || die "生成的 $agent 无效。"

rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>ArxTerrace</string>
    <key>CFBundleDisplayName</key><string>ArxTerrace</string>
    <key>CFBundleIdentifier</key><string>$label.launcher</string>
    <key>CFBundleExecutable</key><string>ArxTerrace</string>
    <key>CFBundleIconFile</key><string>ArxTerrace</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>1.0</string>
    <key>LSUIElement</key><true/>
</dict>
</plist>
PLIST
cat > "$app/Contents/MacOS/ArxTerrace" <<'SCRIPT'
#!/bin/sh
set -a
[ -f "$HOME/.config/arxterrace.env" ] && . "$HOME/.config/arxterrace.env"
set +a
address="http://127.0.0.1:${ARXTERRACE_PORT:-18744}/"
launchctl kickstart "gui/$(id -u)/io.github.arxterrace" >/dev/null 2>&1 || true
i=0
while [ $i -lt 50 ]; do
    if curl --noproxy '*' -fsS "$address" >/dev/null 2>&1; then
        exec open "$address"
    fi
    i=$((i + 1))
    sleep 0.2
done
osascript -e 'display alert "ArxTerrace 未能启动" message "请查看 ~/Library/Logs/ArxTerrace.log，或在项目目录重新运行 ./install-macos.sh。"' >/dev/null 2>&1
exit 1
SCRIPT
chmod +x "$app/Contents/MacOS/ArxTerrace"

# Best-effort icon from logo.svg using tools that ship with macOS; the app works without it.
work=$(mktemp -d)
if qlmanage -t -s 1024 -o "$work" "$project/logo.svg" >/dev/null 2>&1 && [ -f "$work/logo.svg.png" ]; then
    set_dir="$work/ArxTerrace.iconset"
    mkdir "$set_dir"
    for size in 16 32 128 256 512; do
        sips -z $size $size "$work/logo.svg.png" --out "$set_dir/icon_${size}x${size}.png" >/dev/null 2>&1 || true
        double=$((size * 2))
        sips -z $double $double "$work/logo.svg.png" --out "$set_dir/icon_${size}x${size}@2x.png" >/dev/null 2>&1 || true
    done
    iconutil -c icns "$set_dir" -o "$app/Contents/Resources/ArxTerrace.icns" 2>/dev/null || true
fi
rm -rf "$work"

if [ "$start" = 1 ]; then
    launchctl bootout "$domain/$label" 2>/dev/null || true
    launchctl bootstrap "$domain" "$agent" || die "launchd 未能加载 $agent。"
    echo '已安装：ArxTerrace 会在登录后自动运行。从「应用程序」或 Spotlight 打开 ArxTerrace。'
else
    echo "已写入 $agent 和 $app，未启动服务。"
fi
echo '移动项目目录后请重新运行此脚本。卸载：./install-macos.sh --uninstall'
