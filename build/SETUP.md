### Solvers
## Astrometry.net
Installed to system, requires index files.

## Tetra3
Installed via Python package manager (PIP). includes required files. 

## Cedar
An improvement/extension to Tetra3. 

Requires Rust/cargo (https://www.rust-lang.org/tools/install)

Uses new centroiding and solving functionality. 

Clone https://github.com/smroid/cedar-solve to home
Update PYTHONPATH:
`export PYTHONPATH=/home/pi/projects/cedar-solve/tetra3`

Clone https://github.com/smroid/cedar-detect to home
Enter `/cedar-detect` and build `cargo build --release`

Copy executable into cedar-solve
`cp /home/pi/cedar-detect/target/release/cedar-detect-server /home/pi/cedar-solve/tetra3/bin`

### Web control (hotspot)
Install deps: `pip install fastapi uvicorn websockets`

Create a hotspot on the Pi (NetworkManager) and start it on boot:
```
sudo nmcli dev wifi hotspot ifname wlan0 ssid Astroflo password <password>
sudo nmcli con modify Hotspot connection.autoconnect yes
sudo apt install avahi-daemon   # optional: http://rpi.local:8080
```
Join the `Astroflo` Wi-Fi and open `http://10.42.0.1:8080`. The server starts with `main.py`; port/host are under Settings → web (restart to apply).

**Finder camera on the device**: main menu → Settings, select Exposure or Gain with up/down and change it with
left/right. The screen shows when the change is applied and how long ago the last solve was. Raise the exposure (then the gain) when
stars are too faint to solve; lower them when "Over-exposed" shows, and the exposure when stars trail. The web UI has the same
settings with a wider range (Live tab).

**Switching Wi-Fi on the device**: main menu → Settings → `Wi-Fi: Hotspot / Local`. The screen shows the
network and web address. The mode is saved and applied at every start; until you pick one, astroflo leaves
the network alone. (Also in the web settings under network → mode; your browser may be disconnected.)
- Hotspot uses the NetworkManager profile named `Hotspot` created above, on `wlan0`.
- Local tries the Wi-Fi networks saved on the Pi that are in range, by autoconnect priority, then most
  recently used, for up to 60 s. If none can be joined it returns to the hotspot, and tries again at the next start.
- Hidden networks are not found by the scan, so they are not tried.
- `nmcli` must run through `sudo` without a password (the default for the first user on Raspberry Pi OS).
  Check with `sudo -n nmcli general status`.

Save a home network (works out of range and while the hotspot is on):
```
sudo nmcli con add type wifi con-name home ifname wlan0 ssid <ssid> wifi-sec.key-mgmt wpa-psk wifi-sec.psk <password>
```

Telescope (imaging) camera: Settings → imaging camera → backend
- `alpaca`: any ASCOM Alpaca camera server (e.g. ASCOM Remote, INDI Alpaca bridge, ZWO/QHY Alpaca drivers), set `alpaca_address` to `host:port`
- `uvc`: USB/UVC camera at `/dev/video<uvc_index>`

### Imaging with the SV105
The camera sees only about 16' x 9' of sky at 1200 mm, half the Moon's width. Do these once, then image.

**1. Measure the camera** (once, SV105 plugged in, astroflo stopped):
```
python3 tools/sv105_probe.py           # dim, uniform scene: longest exposure and highest gain that work
python3 tools/sv105_probe.py --dark    # telescope capped: image controls that keep faint signal
```
Both write to `data/sv105_limits.json`, which is used at the next start. If `--dark` warns that stacking will be
of limited use, faint galaxies may stay invisible; planets, the Moon and stars are not affected.

**2. Check with the Moon.** Point at it and open main menu -> Imaging. It is hard to miss. If the picture stays
black, look for a cap, or a camera that isn't seated. Focus until the surface is sharp.

**3. Calibrate** (again whenever the finder is realigned or the camera was turned or remounted):
select a bright star or planet, center it in the eyepiece, insert the camera, open Imaging. When the star is in the
picture, select `Calibrate` with up/down, press right, and leave the telescope still for up to 15 seconds
while the star drifts. This measures where the camera points and how it is turned. Not possible within 15 degrees of the pole.
A star diagonal or other odd number of mirrors in front of the camera: turn on `imaging_guide.mirrored` in the settings first.

**4. Image.** Select a target, open Imaging and push the telescope as the arrows say (up/right as on the Navigation screen).

| On the screen | Meaning |
|---|---|
| Rectangle | What the camera sees, with the live picture. Green: target in it. Orange: not calibrated |
| Circle / arrow | The target. The view zooms in as it gets closer |
| `12.3' off` | Total distance. 60' = 1 degree |
| `Planet 2s` | Capture profile, and age of the last finder position. Red: out of date, hold still |
| `Stack 26 (13s)` | Frames added up for clusters and galaxies. Restarts when the target leaves or settings change |

| Button | Does |
|---|---|
| A | Capture (into `saves/manual/`, shown for 3 seconds) |
| B | Back |
| Up / down, left / right | Select a setting, change it. Past either end is `Auto` |
| Joystick press | Auto capture on/off: saves while the target is in the field, into `saves/<target>/` |

**Warnings** along the bottom edge are about the camera you are using: the imaging camera on the Imaging screen, the finder camera
on all other screens.

| Warning | Imaging screen | Other screens |
|---|---|---|
| `Out of focus` | The selected star is wider than 10" | The finder's stars are too wide, and it can't solve |
| `Blocked or cap on?` | Black for 5 seconds although the Moon, a planet or a star of magnitude 4 or brighter should be in the picture | The finder's picture is black |

To check the imaging camera's focus, select a bright star and focus until the warning is gone, then go by eye. Planets, the Moon, clusters
and galaxies never cause this warning. For the Pleiades, focus on Alcyone: the cluster is almost 2 degrees wide, so only one or two of
its stars fit in the picture. Fainter targets show `Not seen: may be too faint` instead of `Blocked or cap on?`. A black picture can also come from strong defocus, clouds or a wrong calibration.
If the directions stop because of the finder camera, the message on the Imaging screen starts with `Finder:`.

**Clusters outside the Messier list.** `Deep Sky` also holds 28 bright NGC clusters. Only targets down to the magnitude in the title are
listed: left raises the limit, right lowers it. The Double Cluster (`NGC 869` and `NGC 884`) shows at the starting limit of 4,
`NGC 457 Owl Cluster` from 6.5. The two halves of the Double Cluster are 29' apart, so image one at a time, and only the middle of each fits
in the picture. The Owl Cluster nearly fits. To focus for either, select the star Ruchbah near the Owl Cluster first.

Profiles (Moon, Planet, Star, Cluster, Galaxy) follow the target; changes you make end when you pick another one.
Each image has a `.json` file with its settings and pointing. A capture of a stack also saves `_stack.png`, the brightened view.
Starting values are in `capture/profiles.py`.

The directions don't depend on the clock, but the Moon's position does: about half a degree per hour. The Pi has no
battery clock, so without internet check the time on the info screen (B in the main menu) before using Moon or planet targets.

Develop off-Pi with simulated cameras: `python -m web.dev_server` → http://localhost:8080

### Running without hardware (Windows, macOS, Linux)
astroflo runs anywhere in the `sim` profile: the finder camera replays images from `test_data/`,
the imaging camera, solver, TFT display and buttons are simulated, and the web UI works as on the Pi.
Python 3.10 or newer.

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt        # Windows: .venv\Scripts\pip ...
.venv/bin/python main.py --profile sim               # web UI on http://localhost:8080
```
`python -m web.dev_server` does the same with its own settings file (`captures/dev_settings.json`).
In the web UI, Settings → Pi display shows the simulated screen with clickable A/B/L/R/U/D/C buttons.

**Profile**: chosen by `--profile`, then `ASTROFLO_PROFILE`, then `runtime.profile` in settings, then
hostname detection (`rpi` → `pi`, anything else → `sim`). Values: `auto`, `pi`, `sim`.

**Per-component backends** (settings → `runtime`, `auto` follows the profile):

| component | pi default | sim default | other choices |
|---|---|---|---|
| `finder_camera` | `rpi` (picamera2) | `images` | |
| `imaging_camera` | `sv105` | `fake` | `none` |
| `solver` | `cedar` | `fake` | `tetra3` (any OS, `pip install -r requirements-solver.txt`) |
| `display` | `tft` | `virtual` | |
| `input` | `gpio` (needs `tft`) | `sim` | |
| `network` | `nmcli` (NetworkManager) | `fake` | |

Asking for a backend that cannot run here (e.g. `cedar` on Windows) stops startup with the reason.

**Other options**
- `finder_camera.source`: image file or folder replayed by the simulated finder camera (default `test_data`), `finder_camera.simulate_exposure`: wait for the exposure time per frame
- `runtime.fake_solve_ra` / `fake_solve_dec`: position reported by the fake solver
- `runtime.fake_sky`: simulated telescope under a moving sky for the fake solver and imaging camera. Open Imaging and
  select a target: the simulated telescope is pushed towards it, and it appears in the picture. `fake_sky_follow` off
  leaves the telescope where `fake_solve_ra`/`fake_solve_dec` put it. `fake_camera_offset_x`/`_y` (arcminutes) and
  `fake_camera_rotation` (degrees) are what Calibrate has to find; `fake_camera_noise` and `fake_camera_black` set
  noise and black level (below 0: faint signal is cut off). Restart to apply
- `runtime.fake_local_network`: turn off to simulate no local network in range (falls back to the hotspot)
- `ASTROFLO_CEDAR_PATH` (or `runtime.cedar_path`): cedar-solve checkout, default `~/cedar-solve`
- `ASTROFLO_SNAPSHOT_DIR`: save virtual display frames there as PNGs (about one per second)
- `main.py --duration SECONDS` exits after that long; `--no-web`; `--port`; `--settings PATH`
- Matplotlib renders with Agg everywhere; set `MPLBACKEND` to override

**Data files**: `data/tyc.fits` is in the repo. Planet/asteroid ephemerides are not; without them
planet targets are disabled. Download `de440s.bsp` (and optionally `sb441-n16.bsp`) from
https://ssd.jpl.nasa.gov/ftp/eph/ into `data/`.

### Tests
```
pip install -r requirements-dev.txt
pytest                      # skipped tests are listed with the reason
pytest -m "not slow"        # skip the end-to-end run of main.py
```
Tests assume no camera, display or Pi. Markers skip tests whose needs are not met: `linux_only`,
`macos_only`, `windows_only`, `pi_only`, `requires_camera("finder"|"imaging")`, `requires_tft`,
`requires_v4l2`, `requires_tetra3`, `requires_ephemeris`. To run the real-hardware tests on the Pi:
```
ASTROFLO_HW_TESTS=1 pytest -m "pi_only or requires_camera or requires_tft"
```
CI (`.github/workflows/tests.yml`) runs the suite on Linux, macOS and Windows.
