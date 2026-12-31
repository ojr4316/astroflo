from abc import ABC, abstractmethod
from typing import Dict

class ClassificationRule(ABC):
    # Stable identifier, short user-facing message and severity ("warning" or "error"). Override in subclasses.
    id: str = "unknown"
    message: str = ""
    severity: str = "warning"
    # Solving a frame proves that sharp stars are visible: such a rule is skipped then
    disproved_by_solve: bool = False

    def __init__(self, priority: int = 0):
        self.priority = priority

    @abstractmethod
    def evaluate(self, metrics: Dict[str, float]) -> bool:
        pass

    @property
    def name(self) -> str:
        return self.__class__.__name__
