""" Warnings about the imaging camera's picture: out of focus, or black although something bright should be in it """
from typing import Optional

from feedback.image_feedback import OK, FeedbackResult
from feedback.rules.BlockedRule import BlockedRule
from feedback.rules.BlurRule import BlurRule

MAX_STAR_ARCSEC = 10.0     # sharp stars are 3" wide, 6" in poor air
MAX_STAR_PX = 10.0         # the same for short focal lengths, where a sharp star is only pixels wide
MIN_SOFT_ARCSEC = 30.0     # for capture.detect.wide_star: a sharp star measures 20" there
BLURRED_FRAMES = 3         # in a row
BLACK_S = 5.0

BLURRED = FeedbackResult(BlurRule.id, BlurRule.message, BlurRule.severity)
BLOCKED = FeedbackResult(BlockedRule.id, BlockedRule.message, BlockedRule.severity)


def is_wide(width_px: float, arcsec_per_px: float) -> bool:
    return width_px > max(MAX_STAR_ARCSEC / arcsec_per_px, MAX_STAR_PX)


class PictureFeedback:
    """ Judges the live view frame by frame """

    def __init__(self):
        self.reset()

    def reset(self):
        self.wide_frames = 0
        self.black_since: Optional[float] = None

    def add(self, time: float, black: bool, expected: bool, star_seen: bool, wide: Optional[bool]) -> FeedbackResult:
        """
        black: nothing at all in the picture; expected: a bright target should be in it;
        star_seen: the target is a star and in this frame; wide: is it out of focus? None: not measured
        """
        if not (black and expected):
            self.black_since = None
        elif self.black_since is None:
            self.black_since = time

        if not star_seen or wide is False:
            self.wide_frames = 0
        elif wide:
            self.wide_frames += 1

        if self.black_since is not None and time - self.black_since >= BLACK_S:
            return BLOCKED
        return BLURRED if self.wide_frames >= BLURRED_FRAMES else OK
