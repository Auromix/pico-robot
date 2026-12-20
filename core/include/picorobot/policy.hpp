#pragma once
#include "model.hpp"

namespace pr {
enum class Mode : int { Demo, Manual, Assist, Host };
class Policy {
  public:
    virtual ~Policy() = default;
    virtual Command sample(const Robot&, const State&, Command requested, int active) const = 0;
};
constexpr float demoDuration = 13.f;
class Transfer final : public Policy {
  public:
    Command sample(const Robot& r, const State& s, Command, int) const override {
        float t = s.time();
        auto ramp = [t](float a, float b) { return smooth((t - a) / (b - a)); };
        Command cmd = home(r);
        auto& tool = cmd.arms[0];
        tool.p = lerp(r.home[0], {startBlock.x, startBlock.y, .028f}, ramp(.55f, 1.6f));
        tool.p.z +=
            .143f * ramp(2.45f, 3.48f) - .131f * ramp(8.65f, 9.64f) + .14f * ramp(10.35f, 11.3f);
        tool.p.x += (goal.x - startBlock.x) * ramp(6.9f, 8.65f);
        tool.close = ramp(1.7f, 2.15f) * (1 - ramp(9.75f, 10.1f));
        return cmd;
    }
};
class Direct final : public Policy {
  public:
    Command sample(const Robot&, const State&, Command c, int) const override { return c; }
};
class Guided final : public Policy {
  public:
    // Only lateral targeting is assisted. Grip and vertical motion stay under user control.
    Command sample(const Robot&, const State& s, Command c, int active) const override {
        auto& t = c.arms[active];
        Vec d = (s.arms[active].holding() ? goal : s.cube.p) - t.p;
        d.z = 0;
        float gain = 1 - smooth((d.norm() - .016f) / .052f);
        t.p += d * gain;
        return c;
    }
};
inline const Policy& policy(Mode m) {
    static const Transfer demo;
    static const Direct manual;
    static const Guided assist;
    if (m == Mode::Demo)
        return demo;
    if (m == Mode::Assist)
        return assist;
    return manual;
}
struct Score {
    float lift{}, hold{}, bestHold{}, settle{};
    bool success = false;
    void observe(const State& s, float dt) {
        bool held = s.arms[0].holding() || s.arms[1].holding();
        float height = s.cube.p.z - halfCube;
        lift = std::max(lift, height);
        hold = held && !s.grounded && height >= .100f ? hold + dt : 0;
        bestHold = std::max(bestHold, hold);
        // Include rotated block corners; its centre alone can fit while an edge overhangs.
        bool inside = true;
        for (int k = 0; k < 8; ++k) {
            Vec p = s.cube.point(Vec{k & 1 ? 1.f : -1.f, k & 2 ? 1.f : -1.f, k & 4 ? 1.f : -1.f} *
                                 halfCube) -
                    goal;
            inside = inside && std::abs(p.x) <= .05f && std::abs(p.y) <= .05f;
        }
        settle = inside && s.grounded && !held && s.velocity.norm() < .025f ? settle + dt : 0;
        success = success || (bestHold >= 3 && settle >= 1);
    }
};
} // namespace pr
