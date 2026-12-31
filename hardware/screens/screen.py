from abc import ABC, abstractmethod
from hardware.input import Input
from hardware.state import UIState

class Screen(ABC):

    def __init__(self, ui_state: UIState, screen_input: Input):
        self.ui_state = ui_state
        self.screen_input = screen_input

    @abstractmethod
    def setup_input(self):
        pass

    def leave(self):
        """ Called when another screen is opened """

    def feedback(self):
        """ Warning to show along the bottom edge, about the camera this screen is for (default: the finder) """
        from analyzer import analyzer
        return analyzer.get_feedback()

    @abstractmethod
    def render(self):
        pass