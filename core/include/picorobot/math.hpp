// Right-handed bench coordinates in metres. X right, Y away from the operator, Z up.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace pr {
constexpr float pi = 3.14159265358979323846f;
inline float bounded(float x, float lo, float hi) {
    return std::clamp(x, lo, hi);
}
inline float unit(float x) {
    return bounded(x, 0, 1);
}
inline float smooth(float t) {
    t = unit(t);
    return t * t * (3 - 2 * t);
}
struct Vec {
    float x{}, y{}, z{};
    Vec operator+(Vec b) const { return {x + b.x, y + b.y, z + b.z}; }
    Vec operator-(Vec b) const { return {x - b.x, y - b.y, z - b.z}; }
    Vec operator-() const { return {-x, -y, -z}; }
    Vec operator*(float s) const { return {x * s, y * s, z * s}; }
    Vec operator/(float s) const { return *this * (1 / s); }
    Vec& operator+=(Vec b) { return *this = *this + b; }
    float dot(Vec b) const { return x * b.x + y * b.y + z * b.z; }
    Vec cross(Vec b) const { return {y * b.z - z * b.y, z * b.x - x * b.z, x * b.y - y * b.x}; }
    float norm() const { return std::sqrt(dot(*this)); }
    Vec normalized() const {
        auto l = norm();
        return l > 1e-8f ? *this / l : Vec{};
    }
    bool valid() const { return std::isfinite(x) && std::isfinite(y) && std::isfinite(z); }
};
constexpr Vec right{1, 0, 0}, forward{0, 1, 0}, up{0, 0, 1};
inline Vec lerp(Vec a, Vec b, float t) {
    return a + (b - a) * t;
}
inline Vec limit(Vec a, float n) {
    float l = a.norm();
    return l > n ? a * (n / l) : a;
}
struct Quat {
    float x{}, y{}, z{}, w{1};
    Vec xyz() const { return {x, y, z}; }
    Quat inverse() const { return {-x, -y, -z, w}; }
    Quat operator*(Quat b) const {
        Vec v = xyz() * b.w + b.xyz() * w + xyz().cross(b.xyz());
        return {v.x, v.y, v.z, w * b.w - xyz().dot(b.xyz())};
    }
    Vec rotate(Vec p) const {
        Vec t = xyz().cross(p) * 2;
        return p + t * w + xyz().cross(t);
    }
    bool valid() const { return std::abs(x * x + y * y + z * z + w * w - 1) < 0.005f; }
    static Quat axis(Vec a, float angle) {
        Vec v = a.normalized() * std::sin(angle * .5f);
        return {v.x, v.y, v.z, std::cos(angle * .5f)};
    }
    static Quat fromZ(Vec d) {
        Vec n = d.normalized();
        if (n.z < -0.99999f)
            return {1, 0, 0, 0};
        float c = std::sqrt(.5f * (1 + n.z));
        return {-n.y / (2 * c), n.x / (2 * c), 0, c};
    }
};
struct Pose {
    Vec p{};
    Quat r{};
    Vec point(Vec v) const { return p + r.rotate(v); }
    Pose operator*(Pose b) const { return {point(b.p), r * b.r}; }
    Pose inverse() const {
        auto q = r.inverse();
        return {q.rotate(-p), q};
    }
    bool valid() const { return p.valid() && r.valid(); }
};
} // namespace pr
