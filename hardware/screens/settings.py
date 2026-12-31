import time

from hardware.screens.imaging import exposure_text
from hardware.screens.screen import Screen
from hardware.state import ScreenState, UIState
from hardware.renderer import render_button_panel, wrap_text
from observation_context import ObservationContext

MODE_LABELS = {"hotspot": "Hotspot", "local": "Local"}


# Finder camera steps. Longer exposures would make solves too old to guide by.
EXPOSURES_US = [ms * 1000 for ms in (50, 100, 150, 200, 300, 400, 500, 600, 800, 1000, 1500, 2000, 3000, 5000)]
GAINS = [1, 2, 4, 6, 8, 10, 12, 14, 16]


def next_value(steps: list, value: float, direction: int) -> float:
    """ The next step above or below; at the end of the range the value stays """
    if direction > 0:
        return next((s for s in steps if s > value), value)
    return next((s for s in reversed(steps) if s < value), value)


class SettingsScreen(Screen):
    """
    Device settings: Wi-Fi mode toggle (own hotspot / local network), and exposure and gain of the finder camera.
    The lines below show the state of what is selected.
    """

    BACK, WIFI, EXPOSURE, GAIN = range(4)

    def __init__(self, ui_state: UIState, screen_input, ctx: ObservationContext, settings=None):
        """ settings: config.SettingsStore that keeps finder camera changes """
        super().__init__(ui_state, screen_input)
        self.network_state = ctx.network_state
        self.camera_state = ctx.camera_state
        self.solver_state = ctx.solver_state
        self.settings = settings
        self.selected = self.WIFI
        self.max_idx = self.GAIN
        self.saved = True

    def setup_input(self):
        self.screen_input.controls['R']["press"] = self.up
        self.screen_input.controls['L']["press"] = self.down
        self.screen_input.controls['A']["press"] = self.select
        self.screen_input.controls['B']["press"] = self.back
        self.screen_input.controls['U']["press"] = lambda: self.change(1)
        self.screen_input.controls['D']["press"] = lambda: self.change(-1)

    def up(self):
        self.selected = self.selected - 1 if self.selected > 0 else self.max_idx

    def down(self):
        self.selected = self.selected + 1 if self.selected < self.max_idx else 0

    def back(self):
        self.ui_state.change_screen(ScreenState.MAIN_MENU)

    def shown_mode(self) -> str:
        """ The saved mode; before one is chosen, the mode the device is in ("" if none) """
        s = self.network_state
        return s.saved_mode if s.saved_mode in MODE_LABELS else s.actual.mode

    def toggle_wifi(self):
        if self.network_state.unavailable:
            return
        self.network_state.request("local" if self.shown_mode() == "hotspot" else "hotspot", if_idle=True)

    def select(self):
        match self.selected:
            case self.BACK: self.back()
            case self.WIFI: self.toggle_wifi()

    def change(self, direction: int):
        """ Step the selected finder camera value. The camera applies it before its next frame. """
        if self.selected not in (self.EXPOSURE, self.GAIN):
            return
        old = exposure, gain = self.camera_state.requested
        if self.selected == self.EXPOSURE:
            exposure = next_value(EXPOSURES_US, exposure, direction)
        else:
            gain = next_value(GAINS, gain, direction)
        if (exposure, gain) == old and self.saved:
            return
        self.camera_state.request(exposure, gain)
        try:
            self.settings.update({"finder_camera": {"exposure_us": int(exposure), "gain": float(gain)}})
            self.saved = True
        except Exception as e:
            print(f"Saving finder camera settings failed: {e}")
            self.saved = False

    def status_lines(self):
        return self.finder_lines() if self.selected in (self.EXPOSURE, self.GAIN) else self.network_lines()

    def finder_lines(self):
        solved = self.solver_state.last_solved
        lines = ["Finder camera: left/right changes"]
        if self.camera_state.applying:
            lines.append("Applying...")
        elif not solved:
            lines.append("Not solved yet")
        else:
            lines.append(f"Last solve: {max(0, time.time() - solved):.0f}s ago")
        if not self.saved:
            lines.append("Not saved: lost after a restart")
        return lines

    def network_lines(self):
        s = self.network_state
        if s.unavailable:
            return ["Wi-Fi control unavailable:"] + wrap_text(s.unavailable)
        if s.switching:
            return ["Switching..."]
        actual = s.actual
        if not actual.mode:
            lines = ["No Wi-Fi connection"]
        else:
            lines = wrap_text(f"{'Hotspot' if actual.mode == 'hotspot' else 'Network'}: {actual.name}")
            if actual.address:
                lines.append(f"http://{actual.address}:{s.web_port}" if s.web_port else actual.address)
        return lines + wrap_text(s.message)

    def render(self):
        label = MODE_LABELS.get(self.shown_mode(), "Not set")
        exposure, gain = self.camera_state.requested
        rows = [f"Wi-Fi: {label}", f"Exposure: {exposure_text(exposure)}", f"Gain: {gain:g}"]
        if self.selected in (self.EXPOSURE, self.GAIN):
            rows[self.selected - 1] = f"<  {rows[self.selected - 1]}  >"
        return render_button_panel("Settings", rows, self.selected, self.status_lines())
