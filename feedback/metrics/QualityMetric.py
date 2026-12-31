import numpy as np
from abc import ABC, abstractmethod
import cv2
from enum import Enum

class Metric(Enum):
    MEAN = "Mean"
    STDDEV = "StdDev"
    SATURATED = "Saturated"
    STAR_WIDTH = "StarWidth"
    PEAK_LEVEL = "PeakLevel"
    SNR = "SNR"
    STARCOUNT = "StarCount"

class QualityMetric(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def compute(self, image: np.ndarray) -> float:
        #Compute a quality metric for an image
        pass

class Mean(QualityMetric):
    def __init__(self):
        super().__init__(Metric.MEAN)
    def compute(self, image: np.ndarray) -> float:
        return np.mean(image)
    
class StdDev(QualityMetric):
    def __init__(self):
        super().__init__(Metric.STDDEV)
    def compute(self, image: np.ndarray) -> float:
        return np.std(image)
    
class Saturated(QualityMetric):
    def __init__(self, threshold: float = 0.95):
        super().__init__(Metric.SATURATED)
        self.threshold = threshold
    def compute(self, image: np.ndarray) -> float:
        return np.sum(image > self.threshold) / image.size
    
class StarWidth(QualityMetric):
    """
    Typical width of the brightest stars in pixels, for a frame of 512 pixels; 0 when there are too few to judge.
    Needs the original brightness levels (0-255), not a normalized image.
    """
    SIZE = 512
    BRIGHTEST = 5       # the median of these ignores the Moon or a planet
    MIN_STARS = 3
    MIN_AREA = 4        # smaller spots are hot pixels

    def __init__(self):
        super().__init__(Metric.STAR_WIDTH)

    def compute(self, image: np.ndarray) -> float:
        size = self.SIZE
        if max(image.shape) > size:
            image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
        height, width = image.shape
        image = image.astype(np.float32)
        background = cv2.medianBlur(np.clip(image, 0, 255).astype(np.uint8), 5).astype(np.float32)
        smooth = cv2.GaussianBlur(image - cv2.blur(background, (65, 65)), (0, 0), 1.0)
        noise = 1.4826 * np.median(np.abs(smooth - np.median(smooth)))
        found = (smooth > max(5 * noise, 1.5)).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(found)
        spots = []
        for i in range(1, count):
            x, y, w, h, area = stats[i]
            if area < self.MIN_AREA or x == 0 or y == 0 or x + w >= width or y + h >= height:
                continue
            values = smooth[y:y + h, x:x + w][labels[y:y + h, x:x + w] == i]
            peak = values.max()
            spots.append((peak, 2 * np.sqrt((values > peak / 2).sum() / np.pi)))
        if len(spots) < self.MIN_STARS:
            return 0.0
        return float(np.median([w for _, w in sorted(spots, reverse=True)[:self.BRIGHTEST]]))

class PeakLevel(QualityMetric):
    """ Brightness (0-255) that all but the brightest 0.1 % of a 512 pixel frame stay below. Needs the original levels. """
    def __init__(self):
        super().__init__(Metric.PEAK_LEVEL)

    def compute(self, image: np.ndarray) -> float:
        size = StarWidth.SIZE
        if max(image.shape) > size:
            image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
        return float(np.percentile(image, 99.9))

class SignalToNoiseRatio(QualityMetric):
    def __init__(self):
        super().__init__(Metric.SNR)
    def compute(self, image: np.ndarray) -> float:
        mean = np.mean(image)
        stddev = np.std(image)
        if stddev == 0:
            return 0
        return mean / stddev