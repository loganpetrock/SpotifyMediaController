# Pico 2W Spotify Media Controller

A custom USB multimedia controller built on a Raspberry Pi Pico 2W with a Waveshare 1.3" IPS LCD display. Controls Spotify playback and volume via the Spotify Web API over Wi-Fi, with real-time now-playing and queue display on screen.

---

## Features

- **Now playing display** — current song, artist, and up next from queue
- **Spotify volume control** — per-app volume via Spotify API (not system volume)
- **Playback controls** — play/pause, previous, next via USB HID media keys
- **Clock** — NTP-synced time displayed in top left corner
- **Volume indicator** — live volume % in top right corner
- **Like button** — save current song to Spotify library
- **Mute toggle** — mute/unmute with memory of previous volume
- **Backlight toggle** — turn display on/off
- **Auto-start** — runs automatically on USB power, no software needed on PC

---

## Hardware

| Component | Details |
|---|---|
| Microcontroller | Raspberry Pi Pico 2W (RP2350, built-in Wi-Fi) |
| Display | Waveshare Pico-LCD-1.3, 240×240 IPS, ST7789 driver |
| Interface | USB-A to Micro-B cable |

The Waveshare LCD plugs directly onto the Pico's 40-pin header. No additional wiring required.

---

## Pin Assignments

### LCD (reserved by Waveshare board, do not reassign)

| Pin | Function |
|---|---|
| GP8 | LCD DC |
| GP9 | LCD CS |
| GP10 | LCD CLK |
| GP11 | LCD MOSI |
| GP12 | LCD RST |
| GP13 | LCD backlight |

### LCD buttons and joystick

| Pin | Button | Action |
|---|---|---|
| GP15 | A | Like current song |
| GP17 | B | Mute toggle |
| GP19 | X | Backlight toggle |
| GP21 | Y | Unassigned |
| GP2 | Joystick up | Volume up (+5%) |
| GP18 | Joystick down | Volume down (-5%) |
| GP16 | Joystick left | Previous track |
| GP20 | Joystick right | Next track |
| GP3 | Joystick center | Play/pause |

---

## Software

**Firmware:** CircuitPython 10.x

### Required libraries (copy to `/lib` on CIRCUITPY drive)

- `adafruit_hid/`
- `adafruit_st7789.mpy`
- `adafruit_display_text/`
- `adafruit_bus_device/`
- `adafruit_display_shapes/`
- `adafruit_sdcard.mpy`
- `adafruit_requests.mpy`
- `adafruit_ntp.mpy`

### Files on CIRCUITPY drive

```
code.py         — main firmware
settings.py     — Wi-Fi and Spotify credentials (keep private)
lib/            — CircuitPython libraries
```

### settings.py format

```python
WIFI_SSID = "your_network_name"
WIFI_PASSWORD = "your_wifi_password"
SPOTIFY_CLIENT_ID = "your_client_id"
SPOTIFY_CLIENT_SECRET = "your_client_secret"
SPOTIFY_REFRESH_TOKEN = "your_refresh_token"
```

---

## Spotify Setup

1. Go to [developer.spotify.com](https://developer.spotify.com) and create a free app
2. Set redirect URI to `http://127.0.0.1:8888/callback`
3. Note your Client ID and Client Secret
4. Run `spotify_auth.py` on your PC to get a refresh token
5. Add all credentials to `settings.py` on the Pico

### Required OAuth scopes

```
user-modify-playback-state
user-read-playback-state
user-read-currently-playing
user-library-modify
```

### Getting your device ID

On first run the firmware calls `GET /v1/me/player/devices` and prints your device ID to the console. Copy it into the `DEVICE_ID` constant in `code.py`.

---

## Spotify API rate limits

The firmware polls Spotify every 10–15 seconds. Running at 3 seconds with multiple endpoints (~3 calls per poll) can exhaust the daily quota (~40k requests). If you hit a 429 rate limit error, the firmware backs off automatically for 60 seconds. Daily quota resets at midnight.

---

## Display layout

```
┌─────────────────────────────┐
│ 10:45AM          VOL 65%    │  ← top bar (time + volume)
├─────────────────────────────┤
│ NOW PLAYING                 │
│ Song Title                  │  ← large text, word wrapped
│ Artist Name                 │
├─────────────────────────────┤
│ UP NEXT                     │
│ Next Song Title             │  ← medium text
│ Next Artist                 │
└─────────────────────────────┘
```

---

## Building and flashing

1. Hold BOOTSEL on Pico, plug in USB — mounts as `RPI-RP2`
2. Drag CircuitPython `.uf2` onto the drive — reboots as `CIRCUITPY`
3. Copy libraries to `lib/`
4. Copy `code.py` and `settings.py` to root
5. Pico runs `code.py` automatically on every boot

---

## Known issues

- Encoder direction detection is unreliable on this EC11 variant — encoder removed from final build in favor of LCD joystick
- Spotify `like` endpoint returns 403 intermittently — requires `user-library-modify` scope and periodic re-authorization
- NTP time sync requires Wi-Fi — time shows `--:--` until connected
- Backlight is binary on/off — true PWM dimming not implemented

---

## Future ideas

- MicroSD card for custom boot images
- Album art display (JPEG decode is slow on Pico, BMP preferred)
- Seek forward/backward within track via joystick
- Playlist browsing
- PWM backlight dimming
- 3D printed or Hammond enclosure
