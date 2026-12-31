from PIL import Image
import numpy as np

from hardware.screens.screen import Screen
from hardware.state import ScreenState
from hardware.state import UIState
from observation_context import CameraState
from hardware.renderer import render_many_text, render_image_with_caption
from analyzer import analyzer

class FocusScreen(Screen):

    def __init__(self, ui_state: UIState, screen_input, camera_state: CameraState):
        super().__init__(ui_state, screen_input)
        self.camera_state = camera_state

    def setup_input(self):        
        self.screen_input.controls['A']["press"] = self.select
        self.screen_input.controls['B']["press"] = self.alt_select

    def select(self):
        self.ui_state.change_screen(ScreenState.NAVIGATE)

    def alt_select(self):
        self.ui_state.change_screen(ScreenState.MAIN_MENU)

    def render(self):
        if self.camera_state.latest_image is None:
            return render_many_text(["Waiting for first image..."])

        best = f"{analyzer.lowest_fwhm:.1f}" if analyzer.fwhm_values else "-"

        latest_image = Image.fromarray(self.camera_state.latest_image)
        pixel, value = analyzer.find_brightest(analyzer.without_sky(latest_image.convert("L")))
        
        # Render small area around the brightest pixel
        half_size = 40
        y_min = max(0, pixel[0] - half_size)
        y_max = min(latest_image.height, pixel[0] + half_size)
        x_min = max(0, pixel[1] - half_size)
        x_max = min(latest_image.width, pixel[1] + half_size)
        cropped_image = latest_image.crop((x_min, y_min, x_max, y_max))

        # resize to screen
        cropped_image = cropped_image.resize((240, 240))

        return render_image_with_caption(
            cropped_image,
            f"FWHM: {analyzer.fwhm_text()}", f"Min FWHM found: {best}"
        )