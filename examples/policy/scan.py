"""Install or set PYTHONPATH=examples/policy, then pass --policy scan:create."""

from math import pi, sin

from pico_robot.model import DT, Target, home


class Scan:
    def __init__(self, pack):
        self.default = home(pack)

    def sample(self, state, requested, arm):
        positions = list(self.default)
        t = state.step * DT
        positions[arm] = Target(
            0.14 * sin(2 * pi * t / 5), -0.08, 0.15 + 0.03 * sin(2 * pi * t / 3)
        )
        return positions


def create(pack):
    return Scan(pack)
