#!/usr/bin/env python3
"""
ssh_hunter.py - flag suspicious SSH logins in a linux server's logs.

How to run it on the server:
 sudo journalctl -u ssh -o short-iso --since "24 hours ago" | python3 ssh_hunter.py

Or on a saved log file:
   python3 ssh_hunter.py saved_log.txt

What it does:
1. Reads the SSH log lines.
2. Finds failed login (real usernames and made-up ones) and successful logins.
3. Counts failures by source IP and by username.
4. Raises an alert when:
   - one IP fails THRESHOLD or more times within WINDOW (brute-force), or
   - an IP logs in successfully right after failing (a guess that may have worked).
"""

import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

# ---- Settings you can tune ------------------------------------------------
THRESHOLD = 5  # this many failures from one IP...
WINDOW = timedelta(minutes=10)  # ...inside this time window = alert
TRUSTED_IPS = {"100.111.255.24"}  # my Mac over Tailscale
# ---------------------------------------------------------------------------

# Log line patterns, matched to what Ubuntu 26.04's SSH server writes.
# (?P<name>...) captures a piece of the line so we can use it by name.

# A real account, but the login failed (no valid key)
#   Connection closed by authenticating user bruce 100.111.255.24 port 63576 [preauth]
FAILED_REAL_USER = re.compile(
    r"Connection closed by authenticating user (?P<user>\S+) (?P<ip>\S+) port \d+ \[preauth\]"
)

# A username that doesn't exist on this server (attackers guess these):
#   Invalid user admin from 100.111.255.24 port 63583
INVALID_USER = re.compile(
    r"Invalid user (?P<user>\S*) from (?P<ip>\S+) port \d+"
)

# A successful login:
#   Accepted publickey for bruce from 100.111.255.24 port 63589 ssh2: ED25519 SHA256:...
ACCEPTED = re.compile(
    r"Accepted (?P<method>\S+) for (?P<user>\S+) from (?P<ip>\S+) port \d+"
)


def parse_time(line):
    """Read the timestamp at the start of a line.

    `journalctl -o short-iso` lines start like: 2026-12-18T02:44:11+00:00
    Returns None if the line doesn't start with a timestamp.
    """
    stamp = line.split(" ", 1)[0]
    try:
        return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None


def worst_window(times):
    """Find the busiest WINDOW for one IP.

    Slides a time window across the sorted failure times and returns
    (most failures inside any one window, when that window started).
    """
    times = sorted(times)
    best_count, best_start = 0, None
    start = 0
    for end in range(len(times)):
        # Move the window's start forward until it fits inside WINDOW.
        while times[end] - times[start] > WINDOW:
            start += 1
        count = end - start + 1
        if count > best_count:
            best_count, best_start = count, times[start]
    return best_count, best_start


def fmt(when):
    return when.strftime("%Y-%m-%d %H:%M:%S %Z")


def main():
    source = open(sys.argv[1]) if len(sys.argv) > 1 else sys.stdin

    failures = []  # (time, ip, user, kind)
    successes = []  # (time, ip, user, method)
    lines_read = 0
    lines_without_time = 0

    # ---- 1. Read and sort every line into failures and successes --------
    for line in source:
        lines_read += 1
        when = parse_time(line)
        if when is None:
            lines_without_time += 1
            continue

        match = FAILED_REAL_USER.search(line)
        if match:
            failures.append((when, match["ip"], match["user"], "real user"))
            continue

        match = INVALID_USER.search(line)
        if match:
            failures.append((when, match["ip"], match["user"], "invalid user"))
            continue

        match = ACCEPTED.search(line)
        if match:
            successes.append((when, match["ip"], match["user"], match["method"]))

    # ---- 2. Count and report
    if lines_read and lines_without_time == lines_read:
        print("No timestamps found. Run journalctl with -o short-iso so each line starts with a date.")
        return 2

    failures_by_ip = defaultdict(list)
    for when, ip, user, kind in failures:
        failures_by_ip[ip].append((when, user))

    user_counts = Counter(user for _, _, user, _ in failures)
    invalid_users = sorted(
        {user for _, _, user, kind in failures if kind == "invalid user"}
    )

    # --- 3. Look for suspicious patterns
    alerts = []

    for ip, events in failures_by_ip.items():
        count, window_start = worst_window([when for when, _ in events])
        if count >= THRESHOLD:
            alerts.append(
                f"BRUTE FORCE? {ip} failed {count} times within "
                f"{int(WINDOW.total_seconds() // 60)} minutes "
                f"(starting {fmt(window_start)})"
            )

    for when, ip, user, method in successes:
        recent_failures = [
            failure
            for failure in failures_by_ip.get(ip, [])
            if when - WINDOW <= failure[0] < when
        ]
        if recent_failures and ip not in TRUSTED_IPS:
            alerts.append(
                f"LOGIN AFTER FAILURES: {user} logged in from {ip} at {fmt(when)}"
                f" after {len(recent_failures)} failed attempts from the same IP. Was this you?"
            )

    # ---- 4. Print the report
    print("=" * 70)
    print("SSH login report")
    print("=" * 70)
    print(f"Log lines read: {lines_read}")
    print(f"Failed logins: {len(failures)}")
    print(f"Successful logins: {len(successes)}")

    print("\nFailed logins by source IP:")
    if not failures_by_ip:
        print("  none")
    for ip, events in sorted(failures_by_ip.items(), key=lambda item: -len(item[1])):
        users = ", ".join(sorted({user for _, user in events}))
        print(f" {ip:<40} {len(events):>3} failed users tried: {users}")

    print("\nMost-tried usernames:")
    if not user_counts:
        print("  none")
    for user, count in user_counts.most_common(10):
        print(f" {user:<20} {count:>3}")

    if invalid_users:
        print("\nUsernames that don't exist on this server (guesses):")
        print("  " + ", ".join(invalid_users))

    print("\nSuccessful logins:")
    if not successes:
        print("  none")
    for when, ip, user, method in successes:
        print(f" {fmt(when)}  {user} from {ip} via {method}")

    if alerts:
        print("\nAlerts:")
        for alert in alerts:
            print(f" . [!] {alert}")
    print()

    # Exit code 1 when there are alerts, so other tools (like a scheduled job) can react.
    return 1 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
