#!/bin/bash
# MySQL Health Check for AgenticOS
# Pings the local MySQL server and sends a macOS notification when it goes down
# or comes back. It never tries to restart MySQL itself: that needs sudo, which a
# background launchd job can't provide.
# Logs only state changes, so the log stays small.

MYSQLADMIN="/usr/local/mysql/bin/mysqladmin"
LOG_DIR="$HOME/.agentic-os"
LOG_FILE="$LOG_DIR/mysql_health.log"
STATE_FILE="$LOG_DIR/mysql_health.state"
FIX_CMD="sudo launchctl kickstart -k system/com.oracle.oss.mysql.mysqld"

mkdir -p "$LOG_DIR"

log_message() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [$1] $2" >> "$LOG_FILE"
}

notify() {
    /usr/bin/osascript -e "display notification \"$2\" with title \"AgenticOS\" subtitle \"$1\" sound name \"Basso\"" >/dev/null 2>&1
}

# mysqladmin ping exits 0 whenever the server is alive, even if the login is
# rejected, so no credentials are needed.
if "$MYSQLADMIN" --connect-timeout=5 -h 127.0.0.1 -P 3306 ping >/dev/null 2>&1; then
    status="up"
else
    status="down"
fi

previous=$(cat "$STATE_FILE" 2>/dev/null || echo "unknown")
echo "$status" > "$STATE_FILE"

if [ "$status" = "down" ]; then
    if [ "$previous" != "down" ]; then
        log_message "ERROR" "MySQL is not responding on 127.0.0.1:3306. Fix: $FIX_CMD"
        notify "MySQL is down" "Run: $FIX_CMD"
    fi
    exit 1
fi

if [ "$previous" = "down" ]; then
    log_message "OK" "MySQL is back up"
    notify "MySQL is back up" "127.0.0.1:3306 is accepting connections"
elif [ "$previous" = "unknown" ]; then
    log_message "OK" "MySQL is running"
fi
exit 0
