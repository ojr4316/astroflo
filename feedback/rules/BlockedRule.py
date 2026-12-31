from feedback.metrics.QualityMetric import Metric
from feedback.rules.ClassificationRule import ClassificationRule

class BlockedRule(ClassificationRule):
    """ The whole frame is black apart from sensor noise, and no stars are visible """
    id = "blocked"
    message = "Blocked or cap on?"
    severity = "error"
    disproved_by_solve = True

    def __init__(self, max_level: float = 15.0, priority: int = 110):
        super().__init__(priority)
        self.max_level = max_level

    def evaluate(self, metrics: dict) -> bool:
        return metrics.get(Metric.PEAK_LEVEL, 255) <= self.max_level and metrics.get(Metric.STAR_WIDTH, 0) == 0
