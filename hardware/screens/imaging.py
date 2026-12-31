import math
import time

from capture.calibration import CALIBRATION_KINDS
from capture.guidance import advice, current_detection, guidance, is_target, valid_calibration
from capture.pointing import SENSOR_HEIGHT_PX, SENSOR_WIDTH_PX, Calibration, pixel_scale, pixel_to_sensor
from capture.profiles import PROFILES, exposure_steps, gain_steps, next_step
from hardware import renderer
from hardware.screens.screen import Screen
from hardware.state import ScreenState, UIState
from observation_context import ObservationContext

RESULT_DISPLAY_S = 3.0
MESSAGE_DISPLAY_S = 6.0
CAPTURE_DISPLAY_S = 3.0


def exposure_text(us: float) -> str:
    ms = us / 1000
    return f"{ms / 1000:.1f}s" if ms >= 1000 else (f"{ms:.0f}ms" if ms >= 10 else f"{ms:.1f}ms")


class ImagingScreen(Screen):
    """
    Guides the telescope to the target and shows what the imaging camera sees.
    A captures, B goes back, up/down selects a setting, left/right changes it, the joystick's press switches auto mode.
    """

    SETTINGS = ("auto", "profile", "exposure", "gain", "stack", "calibrate")

    def __init__(self, ui_state: UIState, screen_input, ctx: ObservationContext):
        super().__init__(ui_state, screen_input)
        self.ctx = ctx
        self.state = ctx.imaging_state
        self.selected = 0
        self.zoom_step = None
        self.shown = None       # captured picture on the screen or already closed
        self.shown_since = None # None: not on the screen

    def setup_input(self):
        self.shown, self.shown_since = self.state.captured, None
        self.zoom_step = None
        self.state.live_view = True
        actions = {'A': self.capture, 'B': self.back, 'C': self.toggle_auto, 'R': lambda: self.select(-1),
                   'L': lambda: self.select(1), 'U': lambda: self.change(1), 'D': lambda: self.change(-1)}
        for button, action in actions.items():
            self.screen_input.controls[button]["press"] = lambda action=action: self.press(action)

    def leave(self):
        self.state.live_view = False

    def feedback(self):
        return self.state.get_feedback()

    def press(self, action):
        """ While a captured picture is shown, any button only closes it """
        if self.captured_picture() is not None:
            self.shown_since = None
        else:
            action()

    # ---------- buttons ----------
    def back(self):
        self.ui_state.change_screen(ScreenState.MAIN_MENU)

    def capture(self):
        self.state.manual_requested.set()

    def toggle_auto(self):
        self.state.auto_enabled = not self.state.auto_enabled

    def select(self, direction: int):
        self.selected = (self.selected + direction) % len(self.SETTINGS)

    def change(self, direction: int):
        s = self.state
        match self.SETTINGS[self.selected]:
            case "auto":
                self.toggle_auto()
            case "profile":
                choices = [None, *PROFILES]
                s.profile_override = choices[(choices.index(s.profile_override) + direction) % len(choices)]
            case "exposure" if s.limits is not None:
                s.exposure_override = next_step(exposure_steps(s.limits), s.exposure_override, s.exposure_us, direction)
            case "gain" if s.limits is not None:
                s.gain_override = next_step(gain_steps(s.limits), s.gain_override, s.gain, direction)
            case "stack":
                choices = [None, True, False]
                s.stack_override = choices[(choices.index(s.stack_override) + direction) % 3]
            case "calibrate" if direction > 0 and not s.calibrating:
                s.calibration_requested.set()

    # ---------- texts ----------
    def setting_text(self) -> str:
        s = self.state
        match self.SETTINGS[self.selected]:
            case "auto":
                return f"Auto capture: {'On' if s.auto_enabled else 'Off'}"
            case "profile":
                if s.profile_override is None:
                    return f"Profile: Auto ({PROFILES[s.profile].label})"
                return f"Profile: {PROFILES[s.profile_override].label}"
            case "exposure":
                return (f"Exposure: Auto ({exposure_text(s.exposure_us)})" if s.exposure_override is None
                        else f"Exposure: {exposure_text(s.exposure_override)}")
            case "gain":
                return f"Gain: Auto ({s.gain:.0f})" if s.gain_override is None else f"Gain: {s.gain_override:.0f}"
            case "stack":
                if s.stack_override is None:
                    return f"Stack: Auto ({'On' if PROFILES[s.profile].stack else 'Off'})"
                return f"Stack: {'On' if s.stack_override else 'Off'}"
            case "calibrate":
                done = valid_calibration(self.ctx) is not None
                return f"Calibrate: {'running' if s.calibrating else 'again' if done else 'start'}"

    def message(self, g, now: float) -> str:
        s = self.state
        if s.calibrating:
            return f"{s.message} ({now - s.message_time:.0f}s)"
        if s.manual_requested.is_set():
            return "Capturing..."
        if s.last_result and s.last_result != "Saved" and now - s.last_result_time < RESULT_DISPLAY_S:
            return s.last_result
        if s.message and now - s.message_time < MESSAGE_DISPLAY_S:
            return s.message
        return advice(self.ctx, g, now, finder=super().feedback())

    def notes(self, g, preview):
        s = self.state
        top_left = [] if g is None else ["In field" if g.in_field else "Not in field"]
        if preview is not None and preview.stacked:
            top_left.append(f"Stack {preview.stacked} ({preview.total_exposure_us / 1e6:.0f}s)")
        return (top_left, self.scale_text(), f"{exposure_text(s.exposure_us)}  gain {s.gain:.0f}",
                f"{'Auto  ' if s.auto_enabled else ''}{s.frames_saved} saved")

    def scale_text(self) -> str:
        radii = renderer.GUIDE_RADII
        return "Field" if self.zoom_step >= len(radii) else f"View {renderer.angle_text(2 * radii[self.zoom_step])}"

    # ---------- drawing ----------
    def captured_picture(self):
        """ The captured picture to show now, or None """
        captured, now = self.state.captured, time.time()
        if captured is not None and captured is not self.shown:
            self.shown, self.shown_since = captured, now
        if self.shown_since is not None and now - self.shown_since >= CAPTURE_DISPLAY_S:
            self.shown_since = None
        return self.shown if self.shown_since is not None else None

    def render(self):
        captured = self.captured_picture()
        if captured is not None:
            lines = [f"Exposure {exposure_text(captured.exposure_us)}   Gain {captured.gain:.0f}"]
            if captured.stacked:
                lines.append(f"Stack of {captured.stacked} frames, {captured.total_exposure_us / 1e6:.0f}s")
            return renderer.render_capture(captured.image, "Saved", lines)

        now, s, target = time.time(), self.state, self.ctx.target_state
        g = guidance(self.ctx, now)
        calibration = valid_calibration(self.ctx)
        k = pixel_scale(self.ctx.telescope_optics.focal_length)
        half = (SENSOR_WIDTH_PX / 2 * k, SENSOR_HEIGHT_PX / 2 * k)
        orient = calibration or Calibration()

        def to_guide(u, v):
            return orient.sensor_to_finder(u * half[0], v * half[1])

        last = len(renderer.GUIDE_RADII)
        seen = current_detection(self.ctx, now)
        if g is None or seen is not None:
            self.zoom_step = last    # what counts is in the picture, also when the prediction is off
        else:
            self.zoom_step = renderer.guide_step(g.distance, 1.1 * math.hypot(*half), self.zoom_step)

        outline = renderer.COLOR_APPROXIMATE if calibration is None else (
            renderer.COLOR_STATUS_OK if g is not None and g.in_field else renderer.COLOR_WHITE)
        marker, direction_text, age = renderer.COLOR_MARKER, "", ""
        if g is not None:
            age = f"{min(g.age, 999):.0f}s" if g.age >= 1 else "now"
            if g.out_of_date:
                marker = renderer.COLOR_OLD
            elif g.centred:
                marker, direction_text = renderer.COLOR_STATUS_OK, "Centred" if g.calibrated else "Centred (approx.)"
        marked = None if g is None else (g.right, g.up)
        if g is not None and not g.calibrated and is_target(self.ctx, seen) and not seen.large:
            # The approximate directions could lead away from what is already in the picture: mark that instead
            marked = orient.sensor_to_finder(*pixel_to_sensor(seen.x, seen.y, self.ctx.telescope_optics.focal_length))
            marker = renderer.COLOR_MARKER
            direction_text = "In view: calibrate now" if target.kind in CALIBRATION_KINDS else "In view"
        preview, warning = s.preview, self.feedback()
        name = (target.name or "Target") if target.has_target() else "No target"
        return renderer.render_guide(
            title=name, title_right=f"{PROFILES[s.profile].label}  {age}".strip(),
            title_right_bad=g is not None and g.out_of_date, preview=None if preview is None else preview.image,
            to_guide=to_guide, target=marked, step=self.zoom_step,
            colors=(outline, marker), notes=self.notes(g, preview), directions=direction_text,
            setting=self.setting_text(), message=self.message(g, now), warning=warning is not None and not warning.ok)
