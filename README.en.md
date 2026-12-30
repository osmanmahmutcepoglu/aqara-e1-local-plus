# Aqara Camera E1 — local control in Home Assistant, extended

**English** | [Türkçe](README.md)

> **Based on [faabsen/aqara-e1-local](https://github.com/faabsen/aqara-e1-local) by Fabian Knaack (MIT).**
> The rooting method, the MQTT bridge, the motor and bus tools and the reverse engineering are that project's work, and its
> commit is kept in this repository's history. This repository adds the features below. Please star the original.

## What this version adds
- **Image flip** — rotates the picture 180° live, without a reboot. The arrow buttons follow the picture.
- **Patrol** — visits the saved presets (or sweeps left/right). Any manual move stops it.
- **Lens correction, on-screen clock, anti-flicker** — live, no reboot, re-applied after boot.
- **Pet tracking and sound tracking** switches, separate from person tracking.
- **Block LAN access** — only Home Assistant and the router can reach the camera; the Aqara app keeps working.
- **Recordings on a timeline** — plays the SD card inside Home Assistant, with motion marked in blue. A camera without a card is
  recorded to a network disk (SMB) instead, without transcoding, and old clips are deleted. Cameras are found automatically.
  Guide (Turkish, with an English setup form): [docs/gecmis-kayitlar.md](docs/gecmis-kayitlar.md).
- **Motion sensor** — the stock motion detection as a Home Assistant sensor, no HomeKit pairing and no SD card needed.
- **Several cameras** — one script for all, with a name per camera (`NAME` in `mqtt.conf`).
- **Clock without internet** also when Home Assistant is on port 80; the time zone is taken from the camera.
- **Dashboard, go2rtc and access notes**: [homeassistant/pano.en.md](homeassistant/pano.en.md).

Root the **Aqara Camera E1** (CH-C01E / `lumi.camera.acn006`, SigmaStar Infinity6E, firmware 4.5.20_0020) and control
everything from Home Assistant over MQTT — **pan/tilt, auto-tracking, privacy, night vision, LED, presets** — with the
camera's internet access blocked. Video goes to HA via local RTSP and can be re-exported to Apple Home with HomeKit Secure Video.

> ⚠️ Rooting flashes a modified rootfs over the camera's own. You can brick the device and you **will void the warranty**.
> **Make a full flash backup first** (`scripts/mtd_backup.sh`) — the `FAC` partition (Wi-Fi MAC + RF calibration) is unique per
> device and cannot be regenerated if lost.
>
> **No soldering is required to flash.** The install uses the camera's own solderless **SD-card recovery mode** (hold reset at
> power-on). A 3.3 V USB-serial on the UART header is *optional* — only a recovery/debug lifeline if a flash goes wrong.
>
> **No Aqara firmware is committed to this repository.** `scripts/fetch_blobs.sh` pulls it from public sources, verified by MD5
> (see [Firmware & AI model](#firmware--ai-model)).

## What you get in Home Assistant
MQTT-discovered device **"Aqara Camera E1"**:

| Entity | Type | Notes |
|---|---|---|
| Pan / Tilt | number | absolute degrees (pan −170..170, tilt −15..52) |
| Up / Down / Left / Right | button | 15° nudges |
| Recalibrate | button | re-home the motors |
| Image flip | switch | 180° rotation, live. Not stored: after a camera reboot the orientation set in the Aqara app is back |
| Patrol | switch | saved presets (2 or more) or pan −60/0/60, `PATROL` seconds per stop; off after a reboot |
| Auto tracking | switch | stock person tracking, works offline |
| Pet tracking / Sound tracking | switch | sets the stock options; **the actual following is not verified yet** |
| Person detection | switch | OFF also disables tracking |
| Privacy mode | switch | stops stream + AI, optional privacy position, restores position afterwards |
| Privacy position | select | Stay / Lens down / Preset 1–4 |
| Night vision | select | Auto / On / Off (direct to vidicond, applies live) |
| Lens correction | switch | live |
| On-screen clock | select | YYYY-MM-DD / DD.MM.YYYY / Off, live |
| Anti-flicker | select | Mode 0–2 (stock values; which one is 50 or 60 Hz is not known yet) |
| Status LED | switch | |
| Block LAN access | switch | off by default, see [below](#block-lan-access) |
| Go to / Save preset 1–4 | button | stored in `/data/ptz/presets` |
| Motion | binary_sensor | stock motion detection; also fires while the camera itself turns |
| Moving | binary_sensor | ON while a bridge move runs (+12 s) — used to suppress self-triggered motion |
| Telnet | switch | root shell on port 23; auto re-opens if the broker is unreachable ~10 min |

## How it works
```
 HA (Mosquitto) ◄──MQTT──► ptz_bridge.sh (on camera, /data/ptz)
                                ├─ motorctl3 ──ioctl──► /dev/mi_motor        (pan/tilt)
                                ├─ aibus ──► /tmp/miio_agent.socket           (arm tracking offline)
                                ├─ aibus ──► /tmp/vidicond.socket             (night vision, flip, lens, clock)
                                ├─ asetprop persist.app.*                     (privacy, person detection, tracking)
                                └─ gpio45 sysfs                               (status LED)
 Stock /etc/init.d/S90app ──► /data/scripts/post_init.sh ──► starts fw_manager + bridge (+ telnetd)
```
Because the hook lives in writable `/data`, the bridge also survives stock firmware updates. The bridge sets the clock itself
(optional NTP server, or HA's HTTP `Date` header), because the stock `ai` refuses to move or report people without a valid time.

Full technical details (ioctl ABI, bus messages, partition map, dead ends): **[docs/donanim-notlari.en.md](docs/donanim-notlari.en.md)**.

## Firmware & AI model
Nothing proprietary is stored here. Both binaries are public and are fetched on demand, pinned by MD5, by
`scripts/fetch_blobs.sh` into `blobs/` (gitignored):

| File | Purpose | Source | MD5 |
|---|---|---|---|
| stock OTA `4.5.20_0020` | holds the `rootfs.bin` you build the mod from | [absent42/Aqara-Firmware-Archive](https://github.com/absent42/Aqara-Firmware-Archive) (GitHub, anonymous) | `a22216a432d80e2b0b5b89872be1e088` |
| AI model `3.6.0` | restores offline auto-tracking (`/res/encModels`) | Aqara public CDN (`cdn.aqara.com`, the URL the camera logs during an AI OTA) | `64d553fd06fc794feb6d7b151efb9b84` |

Both download without any Aqara account or token. The AI model is optional — it is only needed for stock auto-tracking, and
can alternatively be delivered once by the Aqara cloud (see Notes). Run:
```sh
./scripts/fetch_blobs.sh        # -> blobs/firmware_4.5.20_0020.bin, blobs/model_3.6.0.bin
```

## Repository layout
| Path | Purpose |
|---|---|
| `camera/ptz_bridge.sh` | MQTT ↔ camera bridge with HA discovery (runs on the camera) |
| `camera/post_init.sh` | boot hook → `/data/scripts/post_init.sh` |
| `camera/install_ptz.sh` | installer/updater, run on the camera |
| `camera/mqtt.conf.example` | broker settings template |
| `src/motorctl3.c` | `/dev/mi_motor` tool (init / stop / pos / goto / status) |
| `src/recserve.c` | read-only HTTP server for the SD card recordings, answers only `HOST` |
| `custom_components/aqara_e1_history/` | Home Assistant integration and timeline card. Copy it to `/config/custom_components/`, restart, add *Aqara E1 History* and choose a network storage below `/media` |
| `src/aibus.c` | client for the Lumi unix-socket message bus |
| `src/legacy/` | earlier motor tool iterations (kept for reference) |
| `build_tools.sh` | cross-compiles `src/*` to static ARMv7 in `bin/` (podman/docker) |
| `rootfs-mod/build_mod_rootfs.sh` | builds `rootfs.bin.mod` from a stock `rootfs.bin` (root shell, telnet, `/dev/ptmx`) |
| `scripts/fetch_blobs.sh` | downloads + MD5-verifies the stock firmware and AI model into `blobs/` |
| `scripts/mtd_backup.sh` | full NAND backup to SD (`nanddump`, all 13 partitions + SHA256SUMS) |
| `scripts/dev/` | probes and tests used during reverse engineering |
| `recon/` | network probes used before rooting (ports, RTSP auth) |
| `homeassistant/` | HA setup notes, automation and template helper |

## Installation (short version)
1. **Fetch the blobs**: `./scripts/fetch_blobs.sh` (stock firmware + AI model, verified by MD5).
2. **Build the modified rootfs**: extract `rootfs.bin` from the OTA (see *Firmware format* in the reference doc), then on a
   Linux box/container with `squashfs-tools`:
   `sudo rootfs-mod/build_mod_rootfs.sh rootfs.bin rootfs.bin.mod`.
3. **Flash via SD (no soldering)**: put the mod on a FAT32 card as `rootfs.bin`, hold the reset button while powering on.
   **Do it twice** (A/B slots).
4. **Backup**: telnet in, put `scripts/mtd_backup.sh` on the SD card, run it, copy the result off the card.
5. **Broker**: create a Mosquitto login, `cp camera/mqtt.conf.example camera/mqtt.conf` and fill it in.
6. **Build tools**: `./build_tools.sh`.
   For more than one camera, set a different `NAME` in `mqtt.conf` before installing each one.
7. **Install**: in the repo root run `python3 -m http.server 8000`, then on the camera:
   ```sh
   wget -O /tmp/i.sh http://<HOST_IP>:8000/camera/install_ptz.sh && sh /tmp/i.sh <HOST_IP> autostart
   ```
   Reboot the camera once if the installer says it enabled `debug_log`. Stop the web server afterwards; while it runs, the
   password in `mqtt.conf` can be read from the network.
8. **Block the camera's internet** in your router (skip this if you want to keep the Aqara app as a fallback). Follow `homeassistant/kurulum.en.md` for video, HomeKit and automations.

> **Optional UART lifeline:** a 3.3 V USB-serial on RX/TX/GND (115200 8N1, pad location in the reference doc) lets you watch
> U-Boot and recover a bad flash. Not needed for a normal install — SD recovery works even from a bootloop.

**Kill switches:** `touch /data/ptz/DISABLED` (bridge off) · `rm /data/scripts/post_init.sh` (fully stock boot) · UART always works.

## Notes
- Auto-tracking needs the AI model package "algorithm 3.6.0" in `/res/encModels`. Either `fetch_blobs.sh` it and push it to the
  camera (`wget` to `/tmp/lumi_fw_ai.bin`, then `ai_upgrade.sh`), or let the camera receive that AI-only OTA once from the Aqara
  cloud and then block it again.
- RTSP `admin/123456` only exists while `persist.app.debug_log=true` (the installer sets it).
- Never run two `ai` processes and never `killall -9 ai` (IPU deadlock until reboot).
- Do not install firmware updates from the Aqara app; they are untested with this setup.
- `mqtt.conf` and flash backups contain passwords. Both are ignored by git; do not share them, and do not leave a backup on
  the SD card of a camera that is mounted outdoors.
- Tested on four CH-C01E cameras with firmware 4.5.20_0020.

## Block LAN access
The RTSP login is well known (`admin/123456`), so anyone on your network can watch the stream. A router usually cannot filter
traffic between devices in the same network, and the camera's kernel has no netfilter. The bridge therefore uses routes: the
broker (`HOST`) and the router stay reachable, the rest of the `/24` becomes a blackhole, and IPv6 is turned off on `wlan0`.

- Home Assistant, go2rtc on the same host, and the Aqara app (through the internet) keep working.
- Everything else on the LAN gets no answer, **including your PC over telnet** and an iPhone paired directly with the camera.
  Turn the switch off in HA before you use telnet.
- `HOST` must be an IPv4 address in the camera's `/24` and must not change. Reserve it in your router.
- Locked out because HA is gone? Give a PC the IP address of `HOST` for a moment.
- This is access control for a home network, not a full firewall. Devices can still send packets to the camera.

## Disclaimer
Independent research project, not affiliated with Aqara/Lumi. Use at your own risk.

## License
[MIT](LICENSE). Applies to the code and docs in this repository only — no Aqara firmware is included.
Original work © 2026 Fabian Knaack, modifications © 2026 osmanmahmutcepoglu.
