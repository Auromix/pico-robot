// Contact shading is a presentation aid. It never feeds back into either solver.
#pragma once
#include "layout.hpp"
#include "light.hpp"
namespace pr {
constexpr int supportGrid = 8;
constexpr float supportSpan = 2.11f, supportBias = .0011f;
static_assert(supportGrid * supportGrid >= maxObjects);
struct Stamp {
    Vec center{}, u{}, v{};
    float opacity{}, soft{}, box{}, resting{};
    Vec corner(float a, float b) const { return center + u * (a - .5f) + v * (b - .5f); }
};
inline Stamp projectShadow(const World& w, Vec point, Vec axis, Vec size, bool box, float opacity) {
    auto start = point + up * .003f;
    float down = Ray{start, -up}.obstruction(w, 1.3f);
    float gap = bounded(down - .003f - .5f * size.z, 0, 1);
    if (down > 1.20f || down < .001f || gap > .74f)
        return {};
    float fade = opacity / (1 + gap * 11);
    float softness = unit(gap * 11);
    float growth = .80f * gap;
    return {{point.x, point.y, start.z - down + supportBias},
            axis * (supportSpan * size.x + growth),
            up.cross(axis) * (supportSpan * size.y + growth),
            fade,
            softness,
            box ? 1.f - softness : 0.f};
}
inline Stamp contactShadow(const World& w, const Item& item, Pose pose) {
    if (!item.rectangular && item.size.x == item.size.y && item.size.y == item.size.z) {
        auto round = projectShadow(w, pose.p, right, item.size, false, .706f);
        round.resting = 1 - smooth(round.soft * 3.6f);
        return round;
    }
    auto ex = pose.r.rotate(right), ey = pose.r.rotate(forward), ez = pose.r.rotate(up);
    // Keep the long axis of a tipped cylinder aligned with its new footprint.
    Vec axis = (item.rectangular || ez.z > .984f) && std::abs(ex.z) < .98f ? ex : ez;
    axis.z = 0;
    axis = axis.norm() < .001f ? right : axis.normalized();
    auto width = [&](Vec dir) {
        float a = ex.dot(dir) * item.size.x, b = ey.dot(dir) * item.size.y,
              c = ez.dot(dir) * item.size.z;
        if (item.rectangular)
            return std::abs(a) + std::abs(b) + std::abs(c);
        return std::sqrt(a * a + b * b) + std::abs(c);
    };
    auto patch = projectShadow(w, pose.p, axis, {width(axis), width(up.cross(axis)), width(up)},
                               item.rectangular, .735f);
    // Use the baked footprint only in its valid orientation. Crossfade to a
    // soft, projected silhouette as soon as a body tips or leaves the support.
    patch.resting = smooth((ez.z - .985f) / .014f) * (1 - smooth(patch.soft * 3.6f));
    return patch;
}
// Express the horizontal support in local coordinates scaled to a short
// occlusion distance. dot(plane.xyz, localPoint) + plane.w is zero at
// contact even when a mug lies on its side. An absent support returns one.
using SupportPlane = std::array<float, 4>;
constexpr SupportPlane noSupport{0, 0, 0, 1};
inline SupportPlane supportPlane(const World& w, const Item& item, Pose pose) {
    if (!item.movable())
        return noSupport;
    auto stamp = contactShadow(w, item, pose);
    if (stamp.opacity <= 0)
        return noSupport;
    float scale = 1 / bounded(.27f * std::sqrt(item.size.x * item.size.y), .018f, .095f);
    Vec n = pose.r.inverse().rotate(up) * scale;
    return {n.x, n.y, n.z, (pose.p.z - stamp.center.z + supportBias) * scale};
}

// Project the local incident-light gradient onto the two axes of the
// cosine-weighted footprint. Use the isotropic map without a light field.
inline Vec supportGradient(const Stamp& patch, const LightVolume::Sample& light) {
    if (patch.resting <= 0 || patch.opacity <= 0)
        return {};
    auto luma = [&](int i) {
        return .2126f * light[i] + .7152f * light[i + 1] + .0722f * light[i + 2];
    };
    float ceiling = std::max(0.f, luma(12));
    float source = std::max(0.f, light[18]);
    float strength = std::max(.08f, luma(0) + .44f * ceiling + source);
    Vec incident{luma(4) + light[16], luma(8) + light[17], 0};
    Vec local{incident.dot(patch.u.normalized()), incident.dot(patch.v.normalized()), 0};
    return limit(local * (1.45f / strength), .94f);
}
} // namespace pr
