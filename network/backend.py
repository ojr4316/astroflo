""" Wi-Fi backend interface. Implementations only act on the network; policy lives in controller.py. """
from abc import ABC, abstractmethod
from typing import Optional

from observation_context import NetworkStatus

NO_LOCAL_NETWORK = "No local network found"


class NetworkError(RuntimeError):
    """ A network operation failed; the message is short enough to show on the device """


class NetworkBackend(ABC):

    def unavailable_reason(self) -> Optional[str]:
        """ None if the network can be controlled, else why not """
        return None

    @abstractmethod
    def status(self) -> NetworkStatus:
        """ The actual connection right now """

    @abstractmethod
    def start_hotspot(self):
        """ Host the hotspot; raises NetworkError """

    @abstractmethod
    def join_local(self, deadline: float):
        """ Stop the hotspot and join a saved network before `deadline` (time.monotonic()); raises NetworkError """
