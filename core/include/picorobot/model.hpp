#pragma once
#include "pack.hpp"

namespace pr {
constexpr float physicsDt = .002f;
constexpr float halfCube = .025f;
constexpr float openGap = .088f;
constexpr float halfFinger = .006f;
constexpr float cubeMass = .125f;
constexpr Vec startBlock{-.14f, -.08f, halfCube};
constexpr Vec goal{.14f, -.08f, halfCube};
struct Target {
    Vec p{};
    float close{};
};
struct Command {
    Target arms[2]{};
};
struct Arm {
    // First dof() entries are the mechanism. Last two are inward jaw travel in metres.
    std::array<float, 7> q{};
    float normal[2]{};
    float gap() const { return openGap - q[5] - q[6]; }
    bool holding() const { return normal[0] > .01f && normal[1] > .01f; }
};
struct State {
    uint64_t step{};
    Arm arms[2]{};
    Pose cube{startBlock, {}};
    Vec velocity{};
    bool grounded = true;
    float time() const { return float(step) * physicsDt; }
};

struct Links {
    Vec base{}, elbow{}, wrist{};
    Pose tcp{};
    Quat yaw{};
    Vec finger(const Arm& a, int j) const {
        return tcp.point({(j == 0 ? -1.f : 1.f) * (openGap * .5f + halfFinger - a.q[5 + j]), 0, 0});
    }
};
inline Links forwardKinematics(const Robot& r, int i, const Arm& a) {
    const auto& q = a.q;
    Links l{};
    if (r.architecture == Mechanism::Cartesian) {
        l.tcp.p = {q[0], q[1], q[2]};
        l.wrist = l.tcp.p + up * r.tool;
        l.base = {q[0], q[1], .46f};
        l.elbow = l.base;
        return l;
    }
    l.base = r.base[i];
    l.yaw = Quat::axis(up, q[0]);
    const Quat upper = l.yaw * Quat::axis(right, q[1]);
    const Quat lower = upper * Quat::axis(right, q[2]);
    l.elbow = l.base + upper.rotate(-forward * r.upper);
    l.wrist = l.elbow + lower.rotate(-forward * r.lower);
    l.tcp.r = lower * Quat::axis(right, q[3]) * Quat::axis(up, q[4]);
    l.tcp.p = l.wrist - l.tcp.r.rotate(up * r.tool);
    return l;
}

// The bench uses a vertical tool with fixed roll and yaw. Never silently switch elbow branch.
inline bool solve(const Robot& r, int index, Target t, Arm& a) {
    if (index < 0 || index >= r.arms || !t.p.valid() || !std::isfinite(t.close) || t.close < 0 ||
        t.close > 1)
        return false;
    Arm result{};
    auto& q = result.q;
    if (r.architecture == Mechanism::Cartesian) {
        q[0] = t.p.x;
        q[1] = t.p.y;
        q[2] = t.p.z;
    } else {
        Vec d = t.p + up * r.tool - r.base[index];
        float radius = std::hypot(d.x, d.y);
        float c = (d.dot(d) - r.upper * r.upper - r.lower * r.lower) / (2 * r.upper * r.lower);
        if (!(c >= -1 && c <= 1) || radius < .03f)
            return false;
        q[0] = std::atan2(d.x, -d.y);
        q[2] = std::acos(c);
        q[1] =
            -std::atan2(d.z, radius) - std::atan2(r.lower * std::sin(q[2]), r.upper + r.lower * c);
        q[3] = -q[1] - q[2];
        q[4] = -q[0];
    }
    for (int j = 0; j < r.dof(); j++)
        if (q[j] < r.limits[j].low || q[j] > r.limits[j].high)
            return false;
    q[5] = q[6] = .025f * t.close;
    a = result;
    return true;
}
inline Command home(const Robot& r) {
    Command c;
    for (int i = 0; i < r.arms; ++i)
        c.arms[i].p = r.home[i];
    return c;
}
inline bool inVolume(Vec p) {
    return std::abs(p.x) <= .33f && p.y >= -.22f && p.y <= .16f && p.z >= .023f && p.z <= .29f;
}

class Physics {
  public:
    virtual ~Physics() = default;
    virtual bool reset(const Robot&) = 0;
    virtual bool advance(const Command&) = 0;
    virtual const State& state() const = 0;
};
} // namespace pr
