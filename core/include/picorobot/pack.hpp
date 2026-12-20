#pragma once
#include "math.hpp"
#include <string_view>

namespace pr {
constexpr int maxArms = 2, maxAxes = 7;
enum class Motion { Fixed, Revolute, Prismatic, Linkage };
struct Range {
    float low{}, high{};
};
struct Joint {
    Pose mount;
    Vec axis;
    Range limit;
    float velocity, effort, kp, kd;
    bool slide;
    std::string_view name;
};
struct Chain {
    Joint joints[maxAxes];
    Pose tip;
    float seed[maxAxes];
    int axes;
};
struct Node {
    int parent;
    Pose origin;
    Motion motion;
    int arm, slot;
    Vec axis;
    float scale, bias;
};
struct Mount {
    Vec center, size;
};
struct Rig {
    const Chain* chains;
    const Node* nodes;
    int count;
    const Mount* mounts;
    int mountCount;
};
struct Robot {
    std::string_view id, name, fingerprint;
    unsigned color;
    int arms;
    Vec home[maxArms];
    const Rig* rig;
    int dof(int a = 0) const { return rig->chains[a].axes; }
    Range limitAt(int a, int j) const { return rig->chains[a].joints[j].limit; }
};
} // namespace pr
#include "catalog.hpp"
