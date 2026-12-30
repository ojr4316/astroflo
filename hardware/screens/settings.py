from hardware.screens.screen import Screen
from hardware.state import ScreenState, UIState
from hardware.renderer import render_button_panel, wrap_text
from observation_context import NetworkState

MODE_LABELS = {"hotspot": "Hotspot", "local": "Local"}


class SettingsScreen(Screen):
    """ Device settings: Wi-Fi mode toggle (own hotspot / local network) and the actual connection. """

    BACK, WIFI = 0, 1

    def __init__(self, ui_state: UIState, screen_input, network_state: NetworkState):
        super().__init__(ui_state, screen_input)
        self.network_state = network_state
        self.selected = self.WIFI
        self.max_idx = self.WIFI

    def setup_input(self):
        self.screen_input.controls['R']["press"] = self.up
        self.screen_input.controls['L']["press"] = self.down
        self.screen_input.controls['A']["press"] = self.select
        self.screen_input.controls['B']["press"] = self.back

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

    def status_lines(self):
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
        return render_button_panel("Settings", [f"Wi-Fi: {label}"], self.selected, self.status_lines())
