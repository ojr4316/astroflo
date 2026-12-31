import os
import time
import numpy as np
from queue import Empty, Queue
from abc import ABC, abstractmethod
from observation_context import SolverState, TelescopeState
from analyzer import analyzer, Classify, Measure
from capture.camera import Frame

class Solver(ABC):

    def __init__(self, solver_state: SolverState, telescope_state: TelescopeState):
        self.solver_state = solver_state
        self.telescope_state = telescope_state

    @abstractmethod
    def solve(self, image):
        """ Solve input image and return coordinates, or None if failed """
        return None

    exposed = 0.0  # when the image being solved was exposed
    is_real = True  # False: the result says nothing about the image
    solves = 0  # successful solves (for status/tests)

    def process(self, image):
        """ Solve one image or Frame and publish the result; returns the result or None """
        exposed = time.time()
        if isinstance(image, Frame):
            image, exposed = image
        self.exposed = exposed
        analyzer.queue.put(Measure(image)) # before solving, which can take seconds when out of focus
        result = self.solve(image)
        analyzer.queue.put(Classify(image, (result is not None) if self.is_real else None))
        if result is not None:
            coord, roll = result
            self.telescope_state.solve_result(coord, roll, exposed)
            self.solver_state.last_solved = exposed
            self.solves += 1
        return result

    def solver(self, capturer_queue: Queue, stop_event=None): # Run in a separate thread to continuously solve images
        print( self.__class__.__name__ + " started solving")
        while stop_event is None or not stop_event.is_set():
            try:
                latest = capturer_queue.get(timeout=0.5)
                while not capturer_queue.empty(): # skip to the newest frame, so delay never builds up
                    latest = capturer_queue.get_nowait()
            except Empty:
                continue
            if latest is None:
                continue
            self.process(latest)