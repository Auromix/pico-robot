// Optional simulated tool adjustment from three estimated OpenXR body poses.
// The policy runs locally with either solver. It never opens a device or writes a pose.
#pragma once
#include "policy.hpp"

namespace pr {
class BodyTrim final : public Policy {
    Vec neutral{}, last{}, filtered{}, stance{};
    Target base{}, current{};
    int arm = -1;
    uint64_t step = 0;

    // Work in the horizontal stance frame so recentering or moving the entire
    // body in the room cannot displace the tool. Ignore vertical bob and yaw.
    static bool offset(const BodyInput& body, Vec& value, Vec& baseline) {
        for (int i = 0; i < BodyInput::Count; ++i)
            if (!body.valid(i) || !body.poses[i].valid())
                return false;
        auto left = body.poses[BodyInput::LeftLeg].p;
        auto rightFoot = body.poses[BodyInput::RightLeg].p;
        Vec line = rightFoot - left;
        if (std::abs(line.z) > .23f)
            return false;
        line.z = 0;
        if (line.norm() < .09f || line.norm() > 1.05f)
            return false;
        Vec bias = body.poses[BodyInput::Waist].p - (left + rightFoot) * .5f;
        if (bias.z < .26f || bias.z > 1.45f)
            return false;
        baseline = line;
        Vec side = line.normalized();
        value = {bias.dot(side), bias.dot(up.cross(side)), 0};
        return value.norm() < .61f;
    }

  public:
    enum class Status { Ready, Missing, Limit };
    static constexpr float maxDistance = .03f, maxSpeed = .08f, deadband = .018f;
    static bool available(const BodyInput& body) {
        Vec value, baseline;
        return offset(body, value, baseline);
    }
    void clear() {
        arm = -1;
        neutral = last = filtered = stance = {};
    }
    bool start(const PolicyInput& input) {
        clear();
        if (input.active < 0 || input.active >= input.robot.arms ||
            !offset(input.body, neutral, stance))
            return false;
        arm = input.active;
        step = input.state.step;
        last = neutral;
        filtered = {};
        base = observed(input.robot, arm, input.state.arms[arm]);
        current = base;
        current.space = Space::Joint;
        return true;
    }
    Status prepare(const PolicyInput& in) {
        // A large one-frame turn, ankle swap or stride jump means that this
        // frame can no longer be compared with the last one reliably.
        Vec value, baseline;
        if (arm < 0 || arm != in.active || in.state.step < step ||
            !offset(in.body, value, baseline) || std::abs(baseline.norm() - stance.norm()) > .14f ||
            baseline.normalized().dot(stance.normalized()) < .5f || (value - last).norm() > .16f)
            return Status::Missing;
        stance = baseline;
        last = value;
        Vec delta = value - neutral;
        float length = delta.norm();
        if (length > .34f)
            return Status::Missing;
        Vec goal = length <= deadband
                       ? Vec{}
                       : delta * (std::min(maxDistance, (length - deadband) * .25f) / length);
        Vec change = goal - filtered;
        float amount = maxSpeed * std::min(.05f, float(in.state.step - step) * physicsDt);
        step = in.state.step;
        if (amount <= 0 || change.norm() < .000001f)
            return Status::Ready;
        filtered += change.norm() <= amount ? change : change.normalized() * amount;
        Target tool = base;
        tool.p += filtered;
        Arm result;
        if (!solve(in.robot, arm, tool, result, current.joints.data()))
            return Status::Limit;
        // Transmit the already seeded joint solution so local and linked control
        // do not pick different inverse-kinematics branches.
        for (int j = 0; j < in.robot.dof(arm); ++j) {
            auto range = in.robot.limitAt(arm, j);
            if (result.q[j] < range.low || result.q[j] > range.high)
                return Status::Limit;
            current.joints[j] = result.q[j];
        }
        return Status::Ready;
    }
    Command sample(const PolicyInput& in) const override {
        auto result = in.requested;
        if (arm >= 0 && in.active == arm)
            result.arms[arm] = current;
        return result;
    }
};
} // namespace pr
