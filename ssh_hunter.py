#!/usr/bin/env python3
"""
ssh_hunter.py - flag suspicious SSH logins in a linux server's logs.

How to run it on the server:
 sudo journalctl -u ssh -o short-iso --since "24 hours ago" | python3
ssh_hunter.py

Or on a saved log file:
   python3 ssh_hunter.py saved_log.txt

What it does:
1. Reads the SSH logs lines.
2. Finds failed login (real usernames and made-up ones) and successful logins.
3. Counts failures by source IP and by username.
4. Raise an alert when:
   - one IP fails THRESHOLD or more times within WINDOW_MINUTES (brute-force), or
                - an IP logs in successfully right after failing (a guess that may have worked).
"""

import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

# ---- Settings you can tune ------------------------------------------------
THERESHOLD = 5  # this many failures from one IP...
WINDOW = timedelta(miutes=10) #...inside this time window = alert
# ---------------------------------------------------------------------------

# log line patterns, matched to what Ubuntu 26.04's SSH server writes.
# (?P<name>...) captues a piece of the line so we can use it by name.

# A real account, but the login failed (no valid key)
#   Connection closed bu authenticating user bruce 100.111.255.24 port 63576 [preauth]
