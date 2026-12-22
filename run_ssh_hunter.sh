#!/bin/bash
# Run the SSH login report for the last 24 hours and save it with today's date.
mkdir -p "$HOME/reports"
REPORT="$HOME/reports/ssh-report-$(date +%F).txt"
journalctl -u ssh -o short-iso --since "24 hours ago" | python3 "$HOME/ssh_hunter.py" > "$REPORT"
exit ${PIPESTATUS[1]}
