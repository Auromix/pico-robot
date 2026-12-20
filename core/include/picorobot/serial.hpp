#pragma once
#include "pack.hpp"
#include <vector>

namespace pr {
struct KinematicState {
    Vec position[7]{}, axis[7]{};
    Pose tcp{};
};
inline KinematicState serialFK(const Chain& c, const float* q) {
    KinematicState s;
    Pose t{};
    for (int j = 0; j < c.axes; ++j) {
        const Joint& v = c.joints[j];
        t = t * v.mount;
        s.position[j] = t.p;
        s.axis[j] = t.r.rotate(v.axis);
        if (v.slide)
            t.p += s.axis[j] * q[j];
        else
            t.r = t.r * Quat::axis(v.axis, q[j]);
    }
    s.tcp = t * c.tip;
    return s;
}

// Damped least squares in the calibrated six-dimensional tool frame.
inline bool serialIK(const Chain& c, Vec goal, float* out, Quat desired = {},
                     const float* seed = nullptr) {
    constexpr float weight = .22f;
    if (!goal.valid() || !desired.valid())
        return false;
    float q[7]{};
    std::copy_n(seed ? seed : c.seed, c.axes, q);
    for (int iteration = 0; iteration < 44; ++iteration) {
        auto s = serialFK(c, q);
        Vec delta = goal - s.tcp.p;
        Quat err = desired * s.tcp.r.inverse();
        Vec angular = err.xyz() * (err.w < 0 ? -2.f : 2.f);
        if ((delta.dot(delta) < 2.5e-12f && angular.dot(angular) < 1.e-10f) ||
            (iteration > 22 && delta.norm() < .00025f && angular.norm() < .001f)) {
            std::copy_n(q, 7, out);
            return true;
        }
        // Store J transposed. Form just the lower triangle in double precision.
        // Factor J J^T + lambda^2 I and solve with two triangular substitutions.
        double jt[7][6]{};
        for (int j = 0; j < c.axes; ++j) {
            Vec axis = s.axis[j], d = axis.cross(s.tcp.p - s.position[j]);
            Vec a = axis * weight;
            if (c.joints[j].slide) {
                d = axis;
                a = {};
            }
            jt[j][0] = d.x;
            jt[j][1] = d.y;
            jt[j][2] = d.z;
            jt[j][3] = a.x;
            jt[j][4] = a.y;
            jt[j][5] = a.z;
        }
        double error[] = {
            delta.x, delta.y, delta.z, angular.x * weight, angular.y * weight, angular.z * weight};
        double L[6][6]{};
        for (int row = 0; row < 6; ++row) {
            for (int col = 0; col <= row; ++col) {
                double v = (row == col ? 0.000025 : 0.0);
                for (int a = 0; a < c.axes; ++a)
                    v += jt[a][row] * jt[a][col];
                for (int a = 0; a < col; ++a)
                    v -= L[row][a] * L[col][a];
                if (row == col) {
                    if (!(v > 0.0))
                        return false;
                    L[row][col] = std::sqrt(v);
                } else {
                    L[row][col] = v / L[col][col];
                    error[row] -= L[row][col] * error[col];
                }
            }
            error[row] /= L[row][row];
        }
        for (int row = 5; row >= 0; --row) {
            for (int col = row + 1; col < 6; ++col)
                error[row] -= L[col][row] * error[col];
            error[row] /= L[row][row];
        }
        float step[7]{}, scale = 1;
        for (int j = 0; j < c.axes; ++j) {
            double amount = 0;
            for (int k = 0; k < 6; ++k)
                amount += jt[j][k] * error[k];
            if (!std::isfinite(amount))
                return false;
            step[j] = float(amount);
            scale = std::max(scale, std::abs(step[j]) / .34f);
        }
        for (int j = 0; j < c.axes; ++j) {
            auto a = c.joints[j].limit;
            q[j] = bounded(q[j] + step[j] / scale, a.low, a.high);
        }
    }
    return false;
}
} // namespace pr
