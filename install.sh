#!/bin/sh
# Install rex-agent-feed as a LaunchAgent on macOS: it starts at login and
# restarts if it stops. Run it again after moving the folder.
#
#   ./install.sh            install and start
#   ./install.sh uninstall  stop and remove
set -eu

label=com.travelingflwr.rex-agent-feed
plist="$HOME/Library/LaunchAgents/$label.plist"
here=$(cd "$(dirname "$0")" && pwd)
domain="gui/$(id -u)"

launchctl bootout "$domain/$label" 2>/dev/null || true

if [ "${1:-}" = uninstall ]; then
  rm -f "$plist"
  echo "Removed rex-agent-feed."
  exit 0
fi

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
cat >"$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/python3</string><string>$here/server.py</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/rex-agent-feed.log</string>
</dict></plist>
EOF
plutil -lint "$plist" >/dev/null
launchctl bootstrap "$domain" "$plist"
sleep 1
if curl -fsS -o /dev/null http://127.0.0.1:7378/status.json; then
  echo "rex-agent-feed is running at http://127.0.0.1:7378/status.json"
else
  echo "rex-agent-feed didn't answer; see ~/Library/Logs/rex-agent-feed.log" >&2
  exit 1
fi
