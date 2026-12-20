"""Robot-specific mounting, source joint order and grasp-frame conventions."""

from __future__ import annotations

from .description import load, np, pose, rot, transforms

SOURCES = {
    "galbot_g1": (
        "Galbot G1",
        "GalaxyGeneralRobotics/galbot_one_golf_description",
        "b311f5ca1acf506e9b7026397e2c74fb2db11df6",
        "urdf/galbot_one_golf.urdf",
        "Apache-2.0",
    ),
    "unitree_g1": (
        "Unitree G1 / DEX1",
        "unitreerobotics/unitree_ros",
        "37e8cf528f1e2bded0cd615b63b7b66b6881b3cc",
        "robots/g1_description/g1_29dof_mode_15_with_dex1_1.urdf",
        "BSD-3-Clause",
    ),
    "franka": (
        "Franka Panda",
        "google-deepmind/mujoco_menagerie",
        "c78175e250ba36b0c131b8886bdce64eb77bb22a",
        "franka_emika_panda/panda.xml",
        "Apache-2.0",
    ),
}


def mounting(key):
    # The table top is z=0. +x points across the table and +y points away.
    centers = {
        "franka": [0, 0.275, 0],
        "galbot_g1": [0.15, 0.515, -0.8],
        "unitree_g1": [0.13, 0.33, 0],
    }
    rest = {"leg_joint1": 0.6, "leg_joint2": 1.8, "leg_joint3": 1.2} if key == "galbot_g1" else {}
    return pose(centers[key], rot([0.0, 0.0, -np.pi / 2])), rest


def axes(key, side):
    pitch = {"galbot_g1": 0.72, "unitree_g1": 0.45, "franka": np.pi / 2}[key]
    c, s = np.cos(pitch), np.sin(pitch)
    if key == "galbot_g1":
        return (
            [side + "_arm_joint" + str(i + 1) for i in range(7)],
            side + "_gripper_base_link",
            pose([0.169, 0, 0], [[0, -c, -s], [0, s, -c], [1, 0, 0]]),
        )
    if key == "unitree_g1":
        return (
            [
                side + "_" + name + "_joint"
                for name in (
                    "shoulder_pitch",
                    "shoulder_roll",
                    "shoulder_yaw",
                    "elbow",
                    "wrist_roll",
                    "wrist_pitch",
                    "wrist_yaw",
                )
            ],
            side + "_dex1_base_link",
            pose([0.127, 0, 0], [[0, -c, -s], [1, 0, 0], [0, -s, c]]),
        )
    return (
        ["joint" + str(i + 1) for i in range(7)],
        "hand",
        pose([0, 0, 0.1029], [[0, 1, 0], [1, 0, 0], [0, 0, -1]]),
    )


def make_chain(links, key, side, world):
    names, end, local = axes(key, side)
    jointmap = {l.joint: l for l in links.values()}
    path = [jointmap[n] for n in names]
    frames = []
    prior = np.eye(4)
    for l in path:
        parent = world[l.name]
        frames.append(np.linalg.inv(prior) @ parent)
        prior = parent
    tip = np.linalg.inv(prior) @ world[end] @ local
    return path, frames, tip


class Profile:
    def __init__(self, assets, key, root=None):
        self.key = key
        self.links = load(assets, key)
        self.base, self.rest = mounting(key)
        if root is not None:
            self.base[:3, 3] = root
        self.world = transforms(self.links, self.rest, self.base)
        self.chains = [
            make_chain(self.links, key, s, self.world)
            for s in (["panda"] if key == "franka" else ["right", "left"])
        ]


SEEDS = {
    "franka": [[0.877390, -0.730346, -1.369030, -2.697154, -0.977763, 2.233060, -2.041620]],
    "galbot_g1": [
        [0.362307, 0.375439, -1.299781, 1.955119, -1.282668, 0.174304, -0.759320],
        [-0.607377, -0.788743, 1.530777, -2.173281, 1.045662, 0.186270, 1.202729],
    ],
    "unitree_g1": [
        [-0.541854, -1.177215, 0.356864, 0.068354, 1.367635, 0.596668, -0.264355],
        [-0.530571, 0.731791, -0.091824, -0.546781, -1.735494, 1.008075, 1.260626],
    ],
}
