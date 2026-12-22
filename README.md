# Home Lab

Lenovo ThinkBook running Ubuntu Server 26.04.1 LTS, managed over SSH.
I use it to practice Linux administration, networking, and security.

## Log

### Nov 26 – Dec 3, 2026: Ubuntu Server install and offline Wi-Fi setup

**Install**
- Wiped the ThinkBook and installed Ubuntu Server 26.04.1 with OpenSSH.
- Problem: the installer kept crashing while scanning for Wi-Fi networks.
- Workaround: disabled Wireless LAN in the BIOS and installed over Ethernet.

**Getting Wi-Fi working without a cable**
- Turned Wireless LAN back on in the BIOS. The card showed up as `wlp3s0`
  and the system stayed stable.
- `apt` failed with `Temporary failure resolving 'us.archive.ubuntu.com'`
  because the server had no network connection.
- Found that `wpasupplicant`, which netplan needs for Wi-Fi, was never
  installed, because Wi-Fi was off during the install.
- Installed it offline from the installer USB: mounted the stick read-only
  and installed `wpasupplicant` plus its dependency `libpcsclite1` from the
  ISO's `/pool` folder with `dpkg -i`. (`apt install` on the local `.deb`
  still tried to download the dependency, so `dpkg` was the way around it.)
- Wrote a netplan config at `/etc/netplan/60-wifi.yaml`, set it to
  `chmod 600` because it holds the Wi-Fi password, and applied it with
  `netplan try` so a bad config would roll back on its own.
- First attempt failed with `expected mapping (check indentation)`.
  Rewrote the config in one-line YAML flow style to rule out spacing errors.
- Result: connected over Wi-Fi.

**What I learned**
- `Temporary failure resolving` means no network or DNS, not a broken package.
- The Ubuntu Server installer carries `.deb` packages that can be installed offline.
- YAML is strict about indentation, and `netplan try` is a safe way to test
  network changes.

**Next:** system updates, reserve the server's IP on the router, SSH in from
my main laptop, lid-close and battery settings, and the `ufw` firewall.

### Dec 4, 2026: Updates, battery limit, and lid-close setting

**Done**
- Confirmed yesterday's Wi-Fi config works: `wlp3s0` is up and got an
  address from the router over DHCP.
- Ran `sudo apt update && sudo apt upgrade -y`. The login screen now shows
  0 pending updates.
- Turned on Lenovo's battery conservation mode, so the battery stops charging
  at a set level while the laptop stays plugged in as a server.
  - Found the setting with `find /sys -name conservation_mode`.
  - Enabled it with
    `echo 1 | sudo tee $(find /sys -name conservation_mode 2>/dev/null)`
    and confirmed with `cat` (returns `1`).
- Set the server to keep running with the lid closed by adding
  `/etc/systemd/logind.conf.d/lid.conf` with `HandleLidSwitch=ignore`
  (plus the external-power and docked versions). I used a separate drop-in
  file instead of editing the main config.

**What I learned**
- `$(...)` feeds one command's output into another, so you don't have to
  type long paths by hand.
- `<path>` in instructions is a placeholder. Bash reads `<` as a redirect, so
  typing it literally gives `syntax error near unexpected token 'newline'`.
- SSH is for connecting from another machine. The first time you connect,
  compare the host key fingerprint with the one on the server to make sure
  you're connecting to the right machine.
- Spectrum's Advanced WiFi routers are managed in the My Spectrum app, and
  IP reservation there only locks in the address the device already has.

**Next:** reboot and test SSH from my desktop with the lid closed, reserve the
server's IP in the My Spectrum app, and turn on the `ufw` firewall (allow
OpenSSH first).

### Dec 5, 2026: Restart test, IP check, and firewall

**Restart and IP check**
- Rebooted the server and confirmed it reconnected to Wi-Fi on its own.
  Checked its address with `ip a` under `wlp3s0`.
- Decided not to reserve the IP address in the router for now. If SSH stops
  connecting, I'll check `ip a` on the server for the new address. Tailscale
  would give the server a permanent address and name later. Pi-hole would
  need a fixed address, which I'd set on the server in netplan.

**Firewall (ufw)**
- Allowed SSH first with `sudo ufw allow OpenSSH`, then turned the firewall
  on with `sudo ufw enable`. Doing it in that order keeps the firewall from
  cutting off my SSH session.
- `sudo ufw status verbose` shows it active with SSH allowed. All other
  incoming traffic is blocked by default.

**Basic setup is done:** Ubuntu Server, Wi-Fi, updates, SSH, lid-close and
battery settings, and a firewall.

### Dec 10, 2026: Project 1, secure remote access (SSH keys + Tailscale)

**Goal:** reach the server from anywhere, with key-only logins and no ports
opened on my router.

**1. SSH key login**
- Made an `ed25519` key pair on my MacBook Air with `ssh-keygen`, protected
  by a passphrase. The private key stays on the Mac.
- Copied the public key to the server's `~/.ssh/authorized_keys`, with
  `700` permissions on `~/.ssh` and `600` on the file.
- Confirmed the login now asks for my key passphrase instead of the server
  password.

**2. Turned off password logins**
- Added a separate settings file, `/etc/ssh/sshd_config.d/00-hardening.conf`:
  - `PasswordAuthentication no`
  - `KbdInteractiveAuthentication no`
  - `PermitRootLogin no`
- Named it `00-` so SSH reads it first. SSH uses the first value it finds for
  each setting.
- Checked the config with `sudo sshd -t`, confirmed the active settings with
  `sudo sshd -T`, then restarted SSH.
- Tested from the Mac in a second window while keeping the first session open
  as a fallback. Key login works, and
  `ssh -o PubkeyAuthentication=no` is refused with
  `Permission denied (publickey)`.

**3. Tailscale**
- Installed Tailscale on the server with the official install script and ran
  `sudo tailscale up`. Installed the Mac app and signed in with the same account.
- I can now connect with `ssh bruce@homelab` by name, so the changing home IP
  doesn't matter.
- Turned off key expiry for the server in the Tailscale admin console, so it
  stays connected.
- Tested from outside my home network on my phone's hotspot, and it connected.

**What I learned**
- Always check the prompt before running a command. `bruce@homelab` is the
  server and `bruceramirez@Bruces-Air` is my Mac. I ran a test on the server
  by mistake, and it was refused because the private key only lives on the Mac.
- Keep a working session open when changing SSH settings, so a mistake can't
  lock you out.
- Tailscale gives remote access without port forwarding, so nothing on my home
  network is exposed to the internet.

**Next:** Active Directory lab (Windows Server domain, users, Group Policy).

### Dec 14, 2026: Project 2, Pi-hole over Tailscale (part 1)

**Goal:** ad and tracker blocking for my Mac and phone that works anywhere,
using Tailscale instead of router changes. Pi-hole normally needs a fixed IP
and router DNS settings, and my router can only be managed through my ISP's app.

**Installed Pi-hole**
- Installed Pi-hole v6 on the Ubuntu server. I downloaded the installer and
  read it with `less` before running it as root.
- Chose Quad9 (filtered, DNSSEC) as the upstream DNS, kept the default
  blocklist, and turned query logging on.
- Set my own admin password with `sudo pihole setpassword`.
- Tested on the server: `dig @127.0.0.1 example.com` returns a real IP, and
  `dig @127.0.0.1 doubleclick.net` returns `0.0.0.0` (blocked).

**Locked it down to Tailscale only**
- Opened DNS and the dashboard only on the Tailscale connection:
  - `sudo ufw allow in on tailscale0 to any port 53`
  - `sudo ufw allow in on tailscale0 to any port 80 proto tcp`
  - `sudo ufw allow in on tailscale0 to any port 443 proto tcp`
- Set Pi-hole to answer requests from any address
  (`pihole-FTL --config dns.listeningMode ALL`), because Tailscale devices
  connect from `100.x` addresses. The firewall still decides who can reach it.
- Tested from my Mac over Tailscale: DNS lookups through the server work and
  block ad domains, and the dashboard loads at `http://homelab/admin`. A DNS
  lookup to the server's home network address times out, which confirms the
  firewall blocks it.

**What I learned**
- Pi-hole blocks ads at the DNS level: for known ad domains, it answers
  `0.0.0.0` instead of the real address, so the ad never loads.
- Security works in layers: the firewall controls who can reach a service,
  and the service controls how it responds.
- My first SSH attempt timed out, so my next commands ran on my Mac instead
  of the server. Check the prompt before running server commands.

**Next:** turn off Tailscale DNS on the server itself
(`tailscale set --accept-dns=false`), set the server as my Tailscale DNS
server with Override DNS servers on, add my phone, and test on cellular data.

### Dec 16, 2026: Project 2, Pi-hole over Tailscale (part 2, done)

**Pointed my devices at Pi-hole**
- On the server, turned off Tailscale DNS for the server itself
  (`sudo tailscale set --accept-dns=false`). The DNS server keeps using normal
  DNS for its own lookups, so it doesn't loop back through itself.
- In the Tailscale admin console (DNS page), added the server's Tailscale IP
  as a custom global nameserver and turned on **Override DNS servers**, so every
  device on my Tailscale network uses Pi-hole. MagicDNS stays on, so `homelab`
  still works as a name.
- Installed Tailscale on my phone and signed in with the same account.

**How it fits together**

```mermaid
flowchart LR
  Mac[MacBook] -->|DNS over Tailscale| PH[Pi-hole on homelab]
  Phone[Phone] -->|DNS over Tailscale| PH
  PH -->|ad or tracker domain| Block[Blocked: answers 0.0.0.0]
  PH -->|normal domain| Q9[Quad9 upstream DNS]
```

**Tested**
- Pi-hole's Query Log shows requests from both my Mac and my phone, with ad
  and tracker domains blocked.
- Turned off my phone's Wi-Fi and browsed on cellular data. The requests still
  went through Pi-hole, so blocking works away from home.

**Tradeoff I accepted**
- With Override on, my devices get their DNS from the ThinkBook. If it's
  offline, websites won't load until I turn Tailscale off on that device.

**What I learned**
- The difference between a device's own DNS settings and network-wide DNS set
  through Tailscale, and what "override" changes.
- Why a DNS server shouldn't send its own lookups through itself: it creates
  a loop and a single point of failure.

**Project 2 result:** ad and tracker blocking on my Mac and phone from
anywhere, with no ports opened on my router and Pi-hole reachable only
over Tailscale.

**Next:** Project 3, either a Python script that flags failed logins or
Wazuh security monitoring.

### Dec 17, 2026: Project 3, Python script that flags failed logins

- Reads `journalctl -u ssh -o short-iso` output (Ubuntu 26.04 log format)
- Finds failed logins for real users, made-up usernames, and successful logins
- Alerts when one IP fails 5+ times in 10 minutes
- Alerts when an IP logs in successfully right after failing
- Prints a summary report and exits with code 1 when there are alerts
- Tested against a simulated attack: 6 logins without a key, plus
  guesses for admin, root, test and oracle

### Dec 17–18, 2026: Project 3, SSH log-hunting script (Python)

**Goal:** write a script that reads my server's SSH logs, finds failed logins,
and flags suspicious patterns, the way a SOC analyst would.
Script: [`ssh_hunter.py`](ssh_hunter.py)

**1. Made test data**
- From my Mac, failed SSH logins on purpose: 6 attempts as my real user without
  my key, plus attempts as `admin`, `root`, `test` and `oracle`, user names
  attackers commonly guess.

**2. Found the evidence**
- Read the SSH logs with
  `sudo journalctl -u ssh --since "15 min ago" --no-pager`.
- Three kinds of lines mattered:
  - `Connection closed by authenticating user bruce <ip> port ... [preauth]`
    is a real account where the login failed.
  - `Invalid user admin from <ip> port ...` is a user name that doesn't exist.
  - `Accepted publickey for bruce from <ip> port ...` is a successful login.

**3. Wrote the script**
- Three regular expressions match those lines and pull out the time, user and IP.
- Counts failures by IP and by user name, and lists made-up user names separately.
- Two detections:
  - **Brute force:** 5 or more failures from one IP within 10 minutes. It uses a
    sliding time window.
  - **Login after failures:** a successful login from an IP that just failed,
    which could mean a guess worked.
- Returns exit code 1 when there are alerts, so a scheduled job can react later.

**4. Ran it**

```
sudo journalctl -u ssh -o short-iso --since "24 hours ago" | python3 ssh_hunter.py
```

`-o short-iso` adds the year to each timestamp so the script can parse it.
It caught all 10 failures and raised both alerts.

**5. Tuned a false positive**
- The "login after failures" alert fired on my own normal login.
- Added `TRUSTED_IPS` for my Mac's Tailscale address, and skipped **only** that
  alert for trusted IPs. The brute-force alert still applies to every IP,
  because a stolen or hacked laptop should still trigger it.
- After tuning, only the real brute-force alert remains.

**What I learned**
- Pipes (`|`) send one command's output into another program.
- `scp` copies files between machines over SSH.
- Tuning: suppress as narrowly as possible. Ignore one alert for one known
  source, not everything from it.
- `journalctl` only exists on Linux. I ran it on my Mac by mistake, so check
  the prompt first.

**Next:** run the script automatically every day, and save each report.

### Dec 19–20, 2026: Incident: Wi-Fi card froze and took the server offline

**Status:** Fixed with a workaround, now monitoring.

**Summary**
About 33 hours after boot, the server's Wi-Fi card stopped responding and the
server dropped off the network. The console filled with repeated kernel errors.
A reboot restored service. I traced it to a known Linux driver issue with this
Wi-Fi chip and applied a workaround.

**Impact**
- The server was offline: no SSH, and Tailscale couldn't reach it.
- Pi-hole was down too. My Mac and phone get their DNS from it over Tailscale,
  so websites wouldn't load on them until I turned Tailscale off.

**What I saw**
The console was flooded with hundreds of lines per second like:

```
[121361.162907] rtw89_8852be 0000:03:00.0: read rf busy swsi
```

- `rtw89_8852be` is the Linux driver for the ThinkBook's Realtek RTL8852BE Wi-Fi card.
- `read rf busy swsi` means the driver asked the radio for data and the chip
  never answered, so the driver kept retrying.
- `[121361...]` is seconds since boot, about 33.7 hours, so the card ran fine
  for a day and a half before it locked up.

**Root cause**
This is a known problem with this chip on Linux, most often linked to power
saving: the card goes into a low-power state and sometimes fails to wake up.
A reboot resets the chip and reloads the driver, which is why restarting fixed it.
The same card caused the installer crash in November.
Reference: [Linux kernel bug 217978](https://bugzilla.kernel.org/show_bug.cgi?id=217978)

**Fix**
1. Installed pending updates, which can include newer driver and firmware fixes:
   `sudo apt update && sudo apt upgrade -y`
2. Turned off the driver's power-saving features with a module settings file:

   ```
   printf "options rtw89_pci disable_aspm_l1=y disable_aspm_l1ss=y\noptions rtw89_core disable_ps_mode=y\n" | sudo tee /etc/modprobe.d/70-rtw89.conf
   sudo reboot
   ```

**Verification**
- `cat /sys/module/rtw89_core/parameters/disable_ps_mode` returns `Y`, so the
  setting is active.

**Monitoring and next steps**
- This workaround doesn't fix every machine with this chip, so I'm watching for repeats.
- If it happens again, after rebooting I'll check the previous boot's kernel log:
  `journalctl -k -b -1 | grep rtw89 | head -20`
- If it keeps happening, the reliable fix is Ethernet or a USB Wi-Fi adapter
  whose chip has better Linux support.

**What I learned**
- How to read kernel messages: driver name, device address, and seconds since boot.
- `-b -1` in `journalctl` shows logs from the previous boot, which is how you
  investigate a crash after restarting.
- Turning off power saving uses a little more power, which is fine for a server
  that stays plugged in.
- Pi-hole made the server a single point of failure for DNS on my other devices.
  When the server goes down, more than the server breaks.

### Dec 22, 2026: Project 4, automation and monitoring (cron + Healthchecks)

**Goal:** run my SSH log report automatically every day, get an email when it
finds suspicious logins, and get an email if the server goes offline. The Wi-Fi
incident showed I had no way of knowing the server was down unless I looked.

**How it fits together**

```mermaid
flowchart LR
  Cron[cron on homelab] -->|8:00 daily| Wrap[run_ssh_hunter.sh]
  Wrap --> Py[ssh_hunter.py]
  Py --> File[Saved report in ~/reports]
  Wrap -->|exit code + report| HC[Healthchecks.io]
  Cron -->|every 5 min heartbeat| HC
  HC -->|alert found, or heartbeat missed| Email[Email to me]
```

**1. Set the server's time zone**
- `sudo timedatectl set-timezone America/Los_Angeles`, so "8:00" means my local time.
- Restarted cron afterward with `sudo systemctl restart cron`, because cron reads
  the time zone when it starts.

**2. Least privilege for reading logs**
- A scheduled job can't type a `sudo` password, so I didn't run it as admin.
  I added my user to the `systemd-journal` group, which allows reading system
  logs and nothing else:
  `sudo usermod -aG systemd-journal bruce`

**3. Wrapper script:** [`run_ssh_hunter.sh`](run_ssh_hunter.sh)
- Runs the report on the last 24 hours of SSH logs and saves it as
  `~/reports/ssh-report-YYYY-MM-DD.txt`.
- Reads the Python script's exit code with `${PIPESTATUS[1]}`: 0 means clean,
  1 means alerts.
- Sends that code and the report to Healthchecks with `curl`. A code of 1
  marks the check as failed and triggers an email.

**4. Scheduled with cron** (`crontab -l`)

```
0 8 * * * /home/bruce/run_ssh_hunter.sh
*/5 * * * * curl -fsS -m 10 --retry 3 -o /dev/null <ping-url>
```

- The first line runs the daily report at 8:00 a.m.
- The second line is the heartbeat: the server checks in every 5 minutes. If
  Healthchecks hears nothing for 15 minutes, it emails me that the server is down.

**5. Tested**
- The heartbeat check turned green within 5 minutes.
- Ran the report by hand, and Healthchecks received its result.
- Sent a test alert email from Healthchecks.

**What I learned**
- cron schedule fields are minute, hour, day of month, month and day of week.
  `*/5` means every 5 minutes.
- Lines for `crontab -e` go inside the editor, not at the prompt.
- Heartbeat monitoring: the server can't send an alert when it's dead, so an
  outside service alerts when the check-ins stop.
- Ping URLs work like passwords. Anyone with one can send fake check-ins, so
  they stay out of this repo.

**Next:** check whether the server has enough memory for Wazuh (`free -h`).
