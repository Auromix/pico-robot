#pragma once
#include "model.hpp"

namespace pr {
enum class Mode { Direct, Lift, Host, Trim };
struct PolicyInput {
    const Robot& robot;
    const World& world;
    const State& state;
    const Command& requested;
    int active;
    const BodyInput& body;
};
struct Policy {
    virtual ~Policy() = default;
    virtual Command sample(const PolicyInput& frame) const = 0;
};
struct Manual final : Policy {
    Command sample(const PolicyInput& frame) const override { return frame.requested; }
};
// A deterministic local example. Pick the closest eligible object under the
// active tool. No pack-specific names, rewards or scripted body transforms.
class VerticalLift final : public Policy {
    Target from{};
    Vec above{}, bottom{};
    float start = 0;

  public:
    static constexpr float duration = 8.9f;
    int item = -1;
    bool ready(const PolicyInput& in) {
        int a = in.active;
        from = observed(in.robot, a, in.state.arms[a]);
        item = -1;
        float best = .42f;
        auto home = in.robot.home[a];
        for (int i = 0; i < in.world.count; ++i) {
            const auto& obj = in.world.items[i];
            auto p = in.state.objects[i].pose.p;
            if (!obj.movable() || obj.size.x > .076f || obj.size.z < .023f || p.z < -.1f)
                continue;
            Vec d = p - from.p;
            d.z = 0;
            float score = d.norm();
            if (score >= best)
                continue;
            Vec goal = p + up * .003f;
            Vec top = {p.x, p.y, std::max(home.z, goal.z + .143f)};
            Arm result;
            if (!solve(in.robot, a, Target{goal}, result) ||
                !solve(in.robot, a, Target{top}, result))
                continue;
            best = score;
            bottom = goal;
            above = top;
            item = i;
        }
        start = in.state.time();
        return item >= 0;
    }
    bool finished(const State& state) const { return state.time() - start >= duration; }
    Command sample(const PolicyInput& in) const override {
        float t = in.state.time() - start;
        auto step = [&](float x, float y) { return smooth((t - x) / (y - x)); };
        auto cmd = in.requested;
        auto& target = cmd.arms[in.active];
        target = {};
        float k = step(0, 1.18f);
        target.p = lerp(from.p, above, k);
        Quat q = from.r;
        if (q.w < 0)
            q = {-q.x, -q.y, -q.z, -q.w};
        Vec v = q.xyz() * (1 - k);
        float w = q.w * (1 - k) + k;
        float scale = 1 / std::sqrt(w * w + v.dot(v));
        target.r = {v.x * scale, v.y * scale, v.z * scale, w * scale};
        target.p += (bottom - above) * (step(1.22f, 2.74f) - step(7.34f, 8.85f));
        target.p.z += .143f * (step(3.64f, 4.86f) - step(5.32f, 6.55f));
        target.close = from.close * (1 - k) + step(2.77f, 3.44f) * (1 - step(6.66f, 7.21f));
        return cmd;
    }
};
} // namespace pr
