#pragma once
#include "serial.hpp"
#include "world.hpp"
namespace pr {
constexpr float physicsDt = .002f, openGap = .08f, travel = .038f;
using Angles = std::array<float, maxAxes>;
enum class Space { Tool, Joint };
struct Target {
    Vec p{};
    float close{};
    Quat r{};
    Space space = Space::Tool;
    Angles joints{};
};
struct Manipulation {
    int item = -1;
    float value{}; // m or rad for mounted objects
    Vec point{};   // m, centre of mass goal for free objects
};
struct BodyInput {
    enum Index { Waist, LeftLeg, RightLeg, Count };
    std::array<Pose, Count> poses{};
    unsigned mask = 0;
    bool valid(int i) const { return (mask & (1u << i)) != 0; }
};
struct Command {
    Target arms[maxArms]{};
    Manipulation action{};
};
struct Arm {
    // Up to seven driven joints. The last two are independent inward pad strokes in metres.
    std::array<float, 9> q{};
    float normal[2]{};
    float gap() const { return openGap - q[7] - q[8]; }
    bool holding() const { return normal[0] > .01f && normal[1] > .01f; }
};
struct BodyState {
    Pose pose{};
    float value{};
};
struct State {
    uint64_t step{};
    std::array<Arm, maxArms> arms{};
    std::array<BodyState, maxObjects> objects{};
    void clear() {
        step = 0;
        arms.fill(Arm{});
        objects.fill(BodyState{});
    }
    float time() const { return float(step) * physicsDt; }
};
struct Links {
    Vec base{}, elbow{}, wrist{};
    Pose tcp{};
    Vec finger(const Arm& a, int j) const {
        return tcp.point({(j ? 1.f : -1.f) * (.046f - a.q[7 + j]), 0, 0});
    }
};
inline Links forwardKinematics(const Robot& r, int i, const Arm& arm) {
    const auto& chain = r.rig->chains[i];
    auto s = serialFK(chain, arm.q.data());
    return {s.position[0], s.position[chain.axes / 2], s.position[chain.axes - 1], s.tcp};
}
inline bool inVolume(Vec p) {
    return p.valid() && std::abs(p.x) <= 2.f && std::abs(p.y) <= 2.f && std::abs(p.z) <= 2.f;
}
inline bool solve(const Robot& r, int i, const Target& t, Arm& dest, const float* seed = nullptr) {
    if (i < 0 || i >= r.arms || !(t.close >= 0 && t.close <= 1))
        return false;
    Arm a;
    const Chain& c = r.rig->chains[i];
    if (t.space == Space::Joint) {
        for (int j = 0; j < c.axes; ++j) {
            Range l = c.joints[j].limit;
            if (!(t.joints[j] >= l.low && t.joints[j] <= l.high))
                return false;
            a.q[j] = t.joints[j];
        }
    } else if (!inVolume(t.p) || !serialIK(c, t.p, a.q.data(), t.r, seed))
        return false;
    a.q[7] = a.q[8] = travel * t.close;
    dest = a;
    return true;
}
inline Target observed(const Robot& r, int i, const Arm& arm, Space space = Space::Tool) {
    Target out;
    auto p = forwardKinematics(r, i, arm).tcp;
    out.p = p.p;
    out.r = p.r;
    out.close = unit((arm.q[7] + arm.q[8]) / (2 * travel));
    out.space = space;
    for (int j = 0; j < r.dof(i); ++j) {
        Range l = r.limitAt(i, j);
        out.joints[j] = bounded(arm.q[j], l.low, l.high);
    }
    return out;
}
inline void nodeTransforms(const Robot& r, const State& s, std::vector<Pose>& out) {
    out.clear();
    if (!r.rig)
        return;
    out.reserve(r.rig->count);
    for (int i = 0; i < r.rig->count; ++i) {
        const Node& n = r.rig->nodes[i];
        Pose relative = n.origin;
        if (n.motion != Motion::Fixed) {
            const auto& a = s.arms[n.arm];
            float value = a.q[n.slot];
            if (n.motion == Motion::Linkage) {
                // Galbot's parallelogram maps half-aperture to its driver angle.
                float half = .5f * a.gap();
                value = bounded(1.2465f - std::asin(bounded((half - .020f) / .045f, -1.f, 1.f)), 0,
                                1.703f);
            }
            value = value * n.scale + n.bias;
            if (n.motion == Motion::Prismatic)
                relative.p += relative.r.rotate(n.axis * value);
            else
                relative.r = relative.r * Quat::axis(n.axis, value);
        }
        out.push_back(n.parent < 0 ? relative : out[n.parent] * relative);
    }
}
inline Command home(const Robot& r) {
    Command c;
    for (int i = 0; i < r.arms; ++i)
        c.arms[i].p = r.home[i];
    return c;
}
struct Placement {
    int area{};
    Pose pose{};
    float yaw{};
    bool detached{};
};
using Layout = std::array<Placement, maxObjects>;
inline Layout initial(const World& world) {
    Layout points{};
    for (int i = 0; i < world.count; ++i) {
        const Item& o = world.items[i];
        points[i] = {o.area, o.base, o.yaw};
    }
    return points;
}
inline bool validAction(const World& w, const Manipulation& a) {
    if (a.item == -1)
        return true;
    if (a.item < 0 || a.item >= w.count)
        return false;
    const Item& x = w.items[a.item];
    if (x.movable())
        return a.point.valid() && a.point.norm() < 150.f;
    return x.driven() && a.value >= x.lo - .00001f && a.value <= x.hi + .00001f;
}
inline bool initialise(State& s, const Robot& r, const World& w, const Layout& layout) {
    s.clear();
    Command c = home(r);
    for (int a = 0; a < r.arms; ++a)
        if (!solve(r, a, c.arms[a], s.arms[a]))
            return false;
    for (int i = 0; i < w.count; ++i)
        s.objects[i].pose = w.items[i].movable() ? layout[i].pose : w.items[i].base;
    return true;
}
struct Physics {
    virtual ~Physics() = default;
    virtual bool reset(const Robot&, const World&, const Layout&) = 0;
    virtual bool advance(const Command&) = 0;
    virtual const State& state() const = 0;
};
} // namespace pr
