#!/bin/sh
# Update only the checkout containing this script. Never reset or clean a library.
set -eu
die() {
    echo "$1" >&2
    exit 1
}

CDPATH='' cd "$(dirname "$0")"
project=$(pwd -P)
command -v git >/dev/null || die '需要先安装 Git。'
[ "$(git rev-parse --show-toplevel 2>/dev/null)" = "$project" ] ||
    die '请在用 git clone 下载的 ArxTerrace 仓库中运行。ZIP 解压版无法直接拉取更新。'
branch=$(git symbolic-ref --quiet --short HEAD) || die '请先切换到要更新的本地分支。'
git rev-parse --verify '@{upstream}' >/dev/null 2>&1 ||
    die '当前分支没有可用的上游分支。请先确认远端地址和分支跟踪设置。'
changes=$(git status --porcelain --untracked-files=normal)
[ -z "$changes" ] || die '工作区有本地更改。请先运行 git status 检查并妥善保存，未拉取更新。'

before=$(git rev-parse HEAD)
# Even ignored files (e.g. a legacy data/ directory) must survive filename collisions.
git -c "branch.$branch.mergeOptions=--no-overwrite-ignore" pull --ff-only ||
    die '更新失败。请检查上方的 Git 提示，未重启服务。'
if [ "$before" = "$(git rev-parse HEAD)" ]; then
    echo '没有新版本，服务保持运行状态。'
    exit 0
fi

unit=arxterrace.service
label=io.github.arxterrace
agent="$HOME/Library/LaunchAgents/$label.plist"
if command -v systemctl >/dev/null 2>&1; then
    if systemctl --user is-active --quiet "$unit" 2>/dev/null &&
       workdir=$(systemctl --user show --property=WorkingDirectory --value "$unit" 2>/dev/null) &&
       [ "$workdir" = "$project" ]; then
        systemctl --user restart "$unit" ||
            die '代码已更新，服务重启失败。请检查 systemctl --user status arxterrace.service。'
        echo '代码已更新，服务已重启。请刷新浏览器。'
        exit 0
    fi
elif command -v launchctl >/dev/null 2>&1 && [ -f "$agent" ]; then
    # macOS agent written by install-macos.sh.
    if workdir=$(plutil -extract WorkingDirectory raw -o - "$agent" 2>/dev/null) &&
       [ "$workdir" = "$project" ] && launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1; then
        launchctl kickstart -k "gui/$(id -u)/$label" ||
            die '代码已更新，服务重启失败。请查看 ~/Library/Logs/ArxTerrace.log。'
        echo '代码已更新，服务已重启。请刷新浏览器。'
        exit 0
    fi
fi
echo '代码已更新，无法确认此目录有正在运行的服务。请按原方式重启 ArxTerrace，再刷新浏览器。'
