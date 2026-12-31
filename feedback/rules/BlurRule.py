from feedback.metrics.QualityMetric import Metric
from feedback.rules.ClassificationRule import ClassificationRule

class BlurRule(ClassificationRule):
    id = "blurred"
    message = "Out of focus"
    severity = "warning"
    disproved_by_solve = True

    def __init__(self, max_star_width: float = 7.0, priority: int = 10):
        super().__init__(priority)
        self.max_star_width = max_star_width

    def evaluate(self, metrics: dict) -> bool:
        return metrics.get(Metric.STAR_WIDTH, 0) > self.max_star_width
