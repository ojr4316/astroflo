""" Warnings about the imaging camera's picture: out of focus, or black although something bright should be in it """
from typing import Optional

from capture.detect import SATURATED, Detection, Reduced, star_width
from feedback.image_feedback import OK, FeedbackResult
from feedback.rules.BlockedRule import BlockedRule
from feedback.rules.BlurRule import BlurRule

MAX_STAR_ARCSEC = 10.0     # sharp stars are 3" wide, 6" in poor air
MAX_STAR_PX = 10.0         # the same for short focal lengths, where a sharp star is only pixels wide
BLURRED_FRAMES = 3         # in a row
BLACK_S = 5.0

BLURRED = FeedbackResult(BlurRule.id, BlurRule.message, BlurRule.severity)
BLOCKED = FeedbackResult(BlockedRule.id, BlockedRule.message, BlockedRule.severity)


class PictureFeedback:
    """ Judges the live view frame by frame """

    def __init__(self):
        self.reset()

    def reset(self):
        self.wide_frames = 0
        self.black_since: Optional[float] = None

    def add(self, time: float, black: bool, expected: bool, star: Optional[Detection], reduced: Reduced,
            arcsec_per_px: float) -> FeedbackResult:
        """
        black: nothing at all in the picture; expected: a bright target should be in it;
        star: the target in this frame if it is a star
        """
        if not (black and expected):
            self.black_since = None
        elif self.black_since is None:
            self.black_since = time

        if star is None or reduced.bright:
            self.wide_frames = 0
        elif star.peak < SATURATED:     # otherwise wait for the automatic exposure
            width = star_width(reduced.gray, star)
            if width is not None:
                wide = width > max(MAX_STAR_ARCSEC / arcsec_per_px, MAX_STAR_PX)
                self.wide_frames = self.wide_frames + 1 if wide else 0

        if self.black_since is not None and time - self.black_since >= BLACK_S:
            return BLOCKED
        return BLURRED if self.wide_frames >= BLURRED_FRAMES else OK
