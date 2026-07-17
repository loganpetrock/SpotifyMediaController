import board
import busio
import digitalio
import displayio
import terminalio
import time
import wifi
import socketpool
import ssl
import adafruit_requests
import adafruit_st7789
from fourwire import FourWire
from adafruit_display_text import label
import usb_hid
from adafruit_hid.consumer_control import ConsumerControl
from adafruit_hid.consumer_control_code import ConsumerControlCode
import binascii
import settings

# ── Display ────────────────────────────────────────────────────────
displayio.release_displays()
spi1 = busio.SPI(clock=board.GP10, MOSI=board.GP11)
display_bus = FourWire(
    spi1, command=board.GP8, chip_select=board.GP9,
    reset=board.GP12, baudrate=62500000
)
display = adafruit_st7789.ST7789(
    display_bus, width=240, height=240, rowstart=80, rotation=270
)

# Backlight
bl = digitalio.DigitalInOut(board.GP13)
bl.direction = digitalio.Direction.OUTPUT
bl.value = True

# ── Display layout ─────────────────────────────────────────────────
splash = displayio.Group()
display.root_group = splash

# Background
bg_bitmap = displayio.Bitmap(240, 240, 1)
bg_palette = displayio.Palette(1)
bg_palette[0] = 0x000000
bg = displayio.TileGrid(bg_bitmap, pixel_shader=bg_palette)
splash.append(bg)

# Top bar — time (left)
time_label = label.Label(
    terminalio.FONT, text="--:--", color=0xFFFFFF,
    x=10, y=14, scale=2
)
splash.append(time_label)

# Top bar — volume (right)
vol_label = label.Label(
    terminalio.FONT, text="VOL 50%", color=0xFFFFFF,
    x=130, y=14, scale=2
)
splash.append(vol_label)

# Divider under top bar
top_div_bitmap = displayio.Bitmap(240, 1, 1)
top_div_palette = displayio.Palette(1)
top_div_palette[0] = 0x333333
top_div = displayio.TileGrid(top_div_bitmap, pixel_shader=top_div_palette, y=28)
splash.append(top_div)

# NOW PLAYING header
header_label = label.Label(
    terminalio.FONT, text="NOW PLAYING", color=0x1DB954,
    x=10, y=44, scale=1
)
splash.append(header_label)

# Current song line 1
now_label = label.Label(
    terminalio.FONT, text="Connecting...", color=0xFFFFFF,
    x=10, y=64, scale=2
)
splash.append(now_label)

# Current song line 2 (word wrap)
now_label2 = label.Label(
    terminalio.FONT, text="", color=0xFFFFFF,
    x=10, y=84, scale=2
)
splash.append(now_label2)

# Artist
artist_label = label.Label(
    terminalio.FONT, text="", color=0xAAAAAA,
    x=10, y=108, scale=2
)
splash.append(artist_label)

# Divider
div_bitmap = displayio.Bitmap(240, 1, 1)
div_palette = displayio.Palette(1)
div_palette[0] = 0x444444
div = displayio.TileGrid(div_bitmap, pixel_shader=div_palette, y=128)
splash.append(div)

# UP NEXT header
next_header = label.Label(
    terminalio.FONT, text="UP NEXT", color=0x888888,
    x=10, y=142, scale=1
)
splash.append(next_header)

# Next song
next_label = label.Label(
    terminalio.FONT, text="", color=0xCCCCCC,
    x=10, y=162, scale=2
)
splash.append(next_label)

# Next artist
next_artist_label = label.Label(
    terminalio.FONT, text="", color=0x888888,
    x=10, y=184, scale=2
)
splash.append(next_artist_label)

# ── HID ────────────────────────────────────────────────────────────
cc = ConsumerControl(usb_hid.devices)

# ── Buttons ────────────────────────────────────────────────────────
def make_btn(pin):
    b = digitalio.DigitalInOut(pin)
    b.direction = digitalio.Direction.INPUT
    b.pull = digitalio.Pull.UP
    return b

btn_a      = make_btn(board.GP15)
btn_b      = make_btn(board.GP17)
btn_x      = make_btn(board.GP19)
btn_y      = make_btn(board.GP21)
joy_up     = make_btn(board.GP2)
joy_down   = make_btn(board.GP18)
joy_left   = make_btn(board.GP16)
joy_right  = make_btn(board.GP20)
joy_center = make_btn(board.GP3)

print("Buttons initialized")

# ── Wi-Fi ──────────────────────────────────────────────────────────
print("Connecting to Wi-Fi...")
max_attempts = 5
for attempt in range(max_attempts):
    try:
        wifi.radio.connect(settings.WIFI_SSID, settings.WIFI_PASSWORD)
        if wifi.radio.ipv4_address:
            print("Connected:", wifi.radio.ipv4_address)
            break
    except Exception as e:
        print("Attempt", attempt + 1, "failed:", e)
        time.sleep(2)
else:
    print("Wi-Fi failed after all attempts — rebooting")
    import microcontroller
    microcontroller.reset()

pool = socketpool.SocketPool(wifi.radio)
ssl_ctx = ssl.create_default_context()
requests = adafruit_requests.Session(pool, ssl_ctx)

# ── NTP time sync ──────────────────────────────────────────────────
import adafruit_ntp
import rtc

try:
    ntp = adafruit_ntp.NTP(pool, tz_offset=-4)
    rtc.RTC().datetime = ntp.datetime
    print("Time synced")
except Exception as e:
    print("NTP failed:", e)

# ── Spotify ────────────────────────────────────────────────────────
access_token = None
token_expiry = 0
current_volume = 50
is_muted = False
pre_mute_volume = 50

def refresh_access_token():
    global access_token, token_expiry
    print("Refreshing token...")
    credentials = settings.SPOTIFY_CLIENT_ID + ":" + settings.SPOTIFY_CLIENT_SECRET
    encoded = binascii.b2a_base64(credentials.encode()).decode().strip()
    headers = {
        "Authorization": "Basic " + encoded,
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = "grant_type=refresh_token&refresh_token=" + settings.SPOTIFY_REFRESH_TOKEN
    r = requests.post("https://accounts.spotify.com/api/token",
                      headers=headers, data=data)
    j = r.json()
    r.close()
    if "access_token" in j:
        access_token = j["access_token"]
        token_expiry = time.monotonic() + j.get("expires_in", 3600) - 60
        print("Token OK")
    else:
        print("Token error:", j)

def check_token():
    if time.monotonic() > token_expiry:
        refresh_access_token()

def spotify_put(endpoint):
    check_token()
    headers = {
        "Authorization": "Bearer " + access_token,
        "Content-Type": "application/json",
        "Content-Length": "0"
    }
    r = requests.put("https://api.spotify.com" + endpoint, headers=headers)
    code = r.status_code
    r.close()
    return code

def spotify_post(endpoint):
    check_token()
    headers = {
        "Authorization": "Bearer " + access_token,
        "Content-Type": "application/json",
        "Content-Length": "0"
    }
    r = requests.post("https://api.spotify.com" + endpoint, headers=headers)
    code = r.status_code
    r.close()
    return code

def set_volume(pct):
    pct = max(0, min(100, pct))
    code = spotify_put(
        "/v1/me/player/volume?volume_percent=" + str(pct) +
        "&device_id=" + settings.DEVICE_ID
    )
    print("Volume", pct, "->", code)
    return pct

def like_current_song(track_id):
    if not track_id:
        print("No track ID")
        return
    check_token()
    headers = {
        "Authorization": "Bearer " + access_token,
        "Content-Type": "application/json",
        "Content-Length": "0"
    }
    r = requests.put(
        "https://api.spotify.com/v1/me/tracks?ids=" + track_id,
        headers=headers
    )
    print("Liked ->", r.status_code)
    r.close()

def wrap_text(text, max_chars):
    if len(text) <= max_chars:
        return text, ""
    split = text[:max_chars].rfind(" ")
    if split == -1:
        split = max_chars
    return text[:split], text[split:].strip()

def truncate(text, max_chars):
    if len(text) > max_chars:
        return text[:max_chars - 2] + ".."
    return text

def get_now_playing():
    check_token()
    headers = {"Authorization": "Bearer " + access_token}
    try:
        r = requests.get(
            "https://api.spotify.com/v1/me/player/currently-playing",
            headers=headers
        )
        if r.status_code == 204 or r.status_code != 200:
            r.close()
            return None, None, None
        j = r.json()
        r.close()
        track = j.get("item", {})
        song = track.get("name", "Unknown")
        artist = track.get("artists", [{}])[0].get("name", "Unknown")
        track_id = track.get("id", None)
        return song, artist, track_id
    except Exception as e:
        print("Now playing error:", e)
        return None, None, None

def get_queue():
    check_token()
    headers = {"Authorization": "Bearer " + access_token}
    try:
        r = requests.get(
            "https://api.spotify.com/v1/me/player/queue",
            headers=headers
        )
        if r.status_code != 200:
            r.close()
            return None, None
        j = r.json()
        r.close()
        queue = j.get("queue", [])
        if queue:
            next_song = queue[0].get("name", "")
            next_artist = queue[0].get("artists", [{}])[0].get("name", "")
            return next_song, next_artist
        return None, None
    except Exception as e:
        print("Queue error:", e)
        return None, None

def update_display(song, artist, next_song, next_artist):
    if song:
        line1, line2 = wrap_text(song, 12)
        now_label.text = line1
        now_label2.text = line2
    else:
        now_label.text = "Nothing"
        now_label2.text = "playing"
    artist_label.text = truncate(artist, 16) if artist else ""
    next_label.text = truncate(next_song, 16) if next_song else ""
    next_artist_label.text = truncate(next_artist, 16) if next_artist else ""

def update_time():
    t = time.localtime()
    hour = t.tm_hour % 12
    if hour == 0:
        hour = 12
    minute = t.tm_min
    ampm = "AM" if t.tm_hour < 12 else "PM"
    time_label.text = "{:d}:{:02d}{}".format(hour, minute, ampm)

def update_vol_display():
    if is_muted:
        vol_label.text = "MUTE"
    else:
        vol_label.text = "{}%".format(current_volume)

# ── Init ───────────────────────────────────────────────────────────
refresh_access_token()
current_track_id = None
last_poll = 0
last_time_update = 0
update_vol_display()
print("Ready")

# ── Main loop ──────────────────────────────────────────────────────
while True:
    now = time.monotonic()

    # Update time every 30 seconds
    if now - last_time_update > 30:
        update_time()
        last_time_update = now

    # Poll Spotify every 3 seconds
    if now - last_poll > 10:
        song, artist, track_id = get_now_playing()
        next_song, next_artist = get_queue()
        update_display(song, artist, next_song, next_artist)
        if track_id:
            current_track_id = track_id
        last_poll = now

    # Joystick center — play/pause
    if not joy_center.value:
        print(">> PLAY/PAUSE")
        cc.send(ConsumerControlCode.PLAY_PAUSE)
        time.sleep(0.25)

    # Joystick left — previous
    if not joy_left.value:
        print(">> PREV")
        cc.send(ConsumerControlCode.SCAN_PREVIOUS_TRACK)
        time.sleep(0.5)

    # Joystick right — next
    if not joy_right.value:
        print(">> NEXT")
        cc.send(ConsumerControlCode.SCAN_NEXT_TRACK)
        time.sleep(0.5)

    # Joystick up — volume up
    if not joy_up.value:
        current_volume = set_volume(current_volume + 5)
        update_vol_display()
        time.sleep(0.15)

    # Joystick down — volume down
    if not joy_down.value:
        current_volume = set_volume(current_volume - 5)
        update_vol_display()
        time.sleep(0.15)

    # A — like current song
    if not btn_a.value:
        print(">> LIKE")
        like_current_song(current_track_id)
        time.sleep(0.25)

    # B — mute toggle
    if not btn_b.value:
        if is_muted:
            current_volume = set_volume(pre_mute_volume)
            is_muted = False
            print(">> UNMUTE")
        else:
            pre_mute_volume = current_volume
            current_volume = set_volume(0)
            is_muted = True
            print(">> MUTE")
        update_vol_display()
        time.sleep(0.25)

    # X — backlight toggle
    if not btn_x.value:
        bl.value = not bl.value
        print(">> BACKLIGHT:", bl.value)
        time.sleep(0.25)

    # Y — spare
    if not btn_y.value:
        print(">> Y (unassigned)")
        time.sleep(0.25)

    time.sleep(0.005)