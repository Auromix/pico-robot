"""Example plugin. Move a tool in an arc or move the first joint directly."""

import math

from pico_robot.model import DT, JointTarget, Target, home, ik


def create(pack, scene):
    class Algorithm:
        def sample(self, state, request):
            goals = list(request.requested)
            i = request.arm
            rest = home(pack)[i]
            phase = math.sin(state.step * DT * 1.35)
            close = goals[i].close
            if isinstance(goals[i], JointTarget):
                q = list(ik(pack, i, rest)[:-2])
                q[0] -= 0.076 * phase
                goals[i] = JointTarget(tuple(q), close)
            else:
                a = 0.032 * phase
                goals[i] = Target(
                    rest.x,
                    rest.y,
                    rest.z - 0.026 * phase,
                    close,
                    (0.0, 0.0, math.sin(a), math.cos(a)),
                )
            return tuple(goals)

    return Algorithm()
