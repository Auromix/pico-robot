#pragma once
#include "model.hpp"

namespace pr {
// Lightweight offline bench. Kinematic links, compliant dynamic parallel jaws and a
// translation-only dynamic cube. There is no latch or attachment state. For full
// articulated dynamics, torque and 6-DoF object contacts use the Newton adapter.
class Bench final : public Physics {
    const Robot* config = nullptr;
    State current{};
    float jawSpeed[2][2]{};
    static constexpr float jawMass = .05f;
    static constexpr float friction = 1.15f;
    static constexpr float dt = physicsDt;

    void contacts(int i, Vec tcp, Vec v) {
        Arm& a = current.arms[i];
        Vec delta = current.cube.p - tcp;
        // Solve both opposing unilateral constraints with accumulated impulses.
        // Signed travel increases inward for both jaws.
        float push[2]{};
        float tangentialY[2]{}, tangentialZ[2]{};
        bool overlap = std::abs(delta.z) < halfCube + .021f && std::abs(delta.y) < halfCube + .019f;
        if (overlap) {
            for (int pass = 0; pass < 10; ++pass) {
                for (int j = 0; j < 2; ++j) {
                    float sign = j == 0 ? 1.f : -1.f;
                    const float gap = sign * delta.x + .5f * openGap - a.q[5 + j] - halfCube;
                    if (gap < -(2 * halfFinger + halfCube))
                        continue;
                    float rel = (current.velocity.x - v.x) * sign - jawSpeed[i][j];
                    float old = push[j];
                    float bias = (gap < 0 ? .26f : 1.f) * gap / dt;
                    push[j] = std::max(0.f, old - (rel + bias) / (1 / cubeMass + 1 / jawMass));
                    float impulse = push[j] - old;
                    current.velocity.x += sign * impulse / cubeMass;
                    jawSpeed[i][j] -= impulse / jawMass;
                    float y = tangentialY[j] - (current.velocity.y - v.y) * cubeMass;
                    float z = tangentialZ[j] - (current.velocity.z - v.z) * cubeMass;
                    float scale =
                        std::min(1.f, friction * push[j] / std::max(1e-8f, std::hypot(y, z)));
                    current.velocity.y += (y * scale - tangentialY[j]) / cubeMass;
                    current.velocity.z += (z * scale - tangentialZ[j]) / cubeMass;
                    tangentialY[j] = y * scale;
                    tangentialZ[j] = z * scale;
                }
            }
        }
        for (int j = 0; j < 2; ++j) {
            a.normal[j] = push[j] / dt;
            float& q = a.q[5 + j];
            q += jawSpeed[i][j] * dt;
            if (q <= 0 || q >= .043f) {
                q = bounded(q, 0, .043f);
                jawSpeed[i][j] = 0;
            }
        }
    }

  public:
    bool reset(const Robot& r) override {
        State initial{};
        for (int i = 0; i < r.arms; ++i)
            if (!solve(r, i, {r.home[i], 0}, initial.arms[i]))
                return false;
        config = &r;
        current = initial;
        for (auto& arm : jawSpeed)
            for (float& v : arm)
                v = 0;
        return true;
    }
    bool advance(const Command& c) override {
        if (!config)
            return false;
        const auto& r = *config;
        Arm next[2]{};
        Vec before[2]{}, velocity[2]{};
        for (int i = 0; i < r.arms; ++i) {
            const auto& requested = c.arms[i];
            if (!inVolume(requested.p))
                return false;
            before[i] = forwardKinematics(r, i, current.arms[i]).tcp.p;
            Vec step = limit(requested.p - before[i], .36f * dt);
            if (!solve(r, i, {before[i] + step, requested.close}, next[i]))
                return false;
            velocity[i] = step / dt;
        }
        current.velocity.z -= 9.81f * dt;
        for (int i = 0; i < r.arms; ++i) {
            auto& a = current.arms[i];
            for (int j = 0; j < r.dof(); ++j)
                a.q[j] = next[i].q[j];
            for (int j = 0; j < 2; ++j) {
                auto& speed = jawSpeed[i][j];
                float f = bounded(1850 * (next[i].q[5 + j] - a.q[5 + j]) - 19 * speed, -15, 15);
                speed = bounded(speed + f * dt / jawMass, -.18f, .18f);
            }
            contacts(i, before[i], velocity[i]);
        }
        auto& p = current.cube.p;
        auto& v = current.velocity;
        p += v * dt;
        current.grounded = p.z <= halfCube && std::abs(p.x) <= .43f && std::abs(p.y) <= .31f;
        if (current.grounded) {
            p.z = halfCube;
            float impulse = std::max(0.f, -v.z);
            v.z += impulse;
            v += limit({-v.x, -v.y, 0}, .8f * impulse);
        }
        ++current.step;
        return p.valid() && p.z > -.8f;
    }
    const State& state() const override { return current; }
};
} // namespace pr
