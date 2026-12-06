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
