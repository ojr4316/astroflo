import time
import threading
import numpy as np
import cv2
from queue import Queue
from feedback.image_feedback import ImagingFeedback, FeedbackResult, OK
from PIL import Image
from typing import Any, NamedTuple, Optional

class Measure(NamedTuple):
    """ Queue item: update the focus and background measurements """
    image: Any

class Classify(NamedTuple):
    """ Queue item: update the feedback. solved: result of plate solving, None if unknown """
    image: Any
    solved: Optional[bool]

class Analyzer:
    def __init__(self):
        self.enabled = True
        self.queue = Queue()
        self.running = True

        self.background_levels = []
        self.noise_levels = []
        self.fwhm = None        # latest frame, None without a star
        self.fwhm_values = []
        self.lowest_fwhm = float('inf')

        self.feedback = ImagingFeedback()
        self.feedback_max_age = 5.0  # seconds a result stays current without a newer frame
        self._feedback_lock = threading.Lock()
        self._feedback_result = None
        self._feedback_time = None

    def calculate_background_cheap(self, image, level = 5):
        background = cv2.medianBlur(image, level)
        noise = np.std(image - background)

        self.background_levels.append(np.mean(background))
        self.noise_levels.append(noise)

        return np.mean(background), noise

    def calculate_background(self, image, sigma=5.0, iterations=5):
        pixels = image.flatten().astype(float)

        # Perform sigma clipping to remove outliers
        for i in range(iterations):
            mean = np.mean(pixels)
            std = np.std(pixels)
            mask = np.abs(pixels - mean) < (sigma * std)
            pixels = pixels[mask]
            # early stopping if not enough pixels left
            if len(pixels) < 100:
                break
        # Estiamte background and noise levels
        background = np.median(pixels)
        noise = np.std(pixels)

        self.background_levels.append(background)
        self.noise_levels.append(noise)        

        return background, noise

    def _limit_values(self, max_idx: int = 100):
        self.background_levels = self.background_levels[-max_idx:]
        self.noise_levels = self.noise_levels[-max_idx:]
        self.fwhm_values = self.fwhm_values[-max_idx:]

    def add_image(self, image):
        image = np.array(image)
        # Convert to grayscale if not already
        if len(image.shape) == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        image = image.astype(np.float32)
        
        bg, noise = self.calculate_background_cheap(image)
        
        self.fwhm = self.measure_fwhm(image)
        if self.fwhm is not None:
            self.fwhm_values.append(self.fwhm)
            self.lowest_fwhm = min(self.lowest_fwhm, self.fwhm)

        self._limit_values()

    def find_brightest(self, image):
        # blur first to reduce hot pixels/outliers
        blurred = cv2.GaussianBlur(image, (5, 5), 0)
        # Find the brightest pixel
        brightest_value= np.max(blurred)
        brightest_pixel = np.unravel_index(np.argmax(blurred), blurred.shape)
        return brightest_pixel, brightest_value
    
    def without_sky(self, image):
        """ Gray image minus the large-scale sky brightness (glow, vignetting), so the brightest spot is a star """
        image = np.asarray(image, dtype=np.float32)
        small = cv2.resize(image, (64, 64), interpolation=cv2.INTER_AREA)
        sky = cv2.medianBlur(np.clip(small, 0, 255).astype(np.uint8), 25).astype(np.float32)
        return image - cv2.resize(sky, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_LINEAR)

    def measure_fwhm(self, image):
        """
        Width in pixels at half height of the brightest star, None if nothing stands out.
        Smaller is sharper. This is the star that the Focus screen shows.
        """
        above = self.without_sky(image)
        loc, peak = self.find_brightest(above)
        smooth = cv2.GaussianBlur(above, (5, 5), 0)  # like find_brightest
        noise = 1.4826 * np.median(np.abs(smooth - np.median(smooth)))
        if peak < max(7 * noise, 3.0):
            return None
        _, labels = cv2.connectedComponents((smooth > peak / 2).astype(np.uint8))
        return float(2 * np.sqrt((labels == labels[loc]).sum() / np.pi))

    def fwhm_text(self) -> str:
        return "no star" if self.fwhm is None else f"{self.fwhm:.1f}"

    def get_latest(self):
        if not self.fwhm_values:
            return None
        
        latest_index = -1
        return {
            'background': self.background_levels[latest_index],
            'noise': self.noise_levels[latest_index],
            'fwhm': self.fwhm
        }
    
    def set_feedback(self, result: FeedbackResult):
        """ Record the latest classification (including OK, so good frames clear warnings). """
        with self._feedback_lock:
            self._feedback_result = result
            self._feedback_time = time.time()

    def get_feedback(self) -> FeedbackResult:
        """ Current feedback; OK before any frame or once the last result is stale. """
        result, age = self.get_feedback_with_age()
        return result

    def get_feedback_with_age(self):
        """ (result, age in seconds or None). Stale or missing results read as OK. """
        with self._feedback_lock:
            result, stamp = self._feedback_result, self._feedback_time
        if result is None:
            return OK, None
        age = time.time() - stamp
        if age > self.feedback_max_age:
            return OK, age
        return result, age

    def handle(self, job):
        image = np.array(Image.fromarray(np.asarray(job.image)).convert("L"))
        if isinstance(job, Classify):
            self.set_feedback(self.feedback.classify(image, job.solved))
        else:
            self.add_image(image)

    def process(self):
        while self.running:
            job = self.queue.get(block=True)
            if job is not None and self.running:
                self.handle(job)

    def stop(self):
        """ End process(): a thread still working on an image while Python shuts down crashes the process """
        self.running = False
        self.queue.put(None)  # wake it up

analyzer = Analyzer()