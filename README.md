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
