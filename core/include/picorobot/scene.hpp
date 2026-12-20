#pragma once
#include "layout.hpp"
#include <array>

namespace pr {
// Each engine consumes the same metre-scale instance stream. Dimensions are
// diameters, not radii, and every primitive has local bounds [-.5,.5].
enum class Shape { Box, Rounded, Tube, Orb, Count };
enum class Surface { Paint, Metal, Rubber, Lamp, Bench, Floor, Wall, Mark, Block };
struct Part {
    Shape shape;
    Pose pose;
    Vec size;
    unsigned color;
    Surface surface;
    bool shadow;
};
struct Scene {
    static constexpr unsigned pearl = 0xe5ebee, white = 0xf7fafc, steel = 0x9cabb8,
                              black = 0x182334, slate = 0x334458, graphite = 0x263547,
                              cyan = 0x31e7ed, lime = 0x48e3a1, amber = 0xffad34;
    std::vector<Part> parts;
    Scene() { parts.reserve(420); }
    void add(Shape shape, Vec p, Vec d, unsigned color, Surface mat, Quat r = {},
             bool shadow = true) {
        parts.push_back({shape, {p, r}, d, color, mat, shadow});
    }
    void box(Vec p, Vec d, unsigned color, Surface m = Surface::Paint, Quat r = {}) {
        add(Shape::Box, p, d, color, m, r);
    }
    void soft(Vec p, Vec d, unsigned color, Surface m = Surface::Paint, Quat r = {}) {
        add(Shape::Rounded, p, d, color, m, r);
    }
    void rod(Vec p, Vec axis, float diameter, float length, unsigned color,
             Surface m = Surface::Metal) {
        add(Shape::Tube, p, {diameter, diameter, length}, color, m, Quat::fromZ(axis));
    }
    void line(Vec a, Vec b, float width, unsigned color, Surface m = Surface::Lamp) {
        Vec d = b - a;
        if (d.norm() < .00001f)
            return;
        rod((a + b) * .5f, d, width, d.norm(), color, m);
    }
    void orb(Vec p, float diameter, unsigned color, Surface m = Surface::Paint) {
        add(Shape::Orb, p, {diameter, diameter, diameter}, color, m);
    }
    void background() {
        // A quiet studio with a continuous cove and peripheral scale references.
        add(Shape::Box, {0, 0, -.825f}, {14, 14, .05f}, 0x202e41, Surface::Floor, {}, false);
        for (int i = 0; i < 28; i++) {
            float a = 2 * pi * i / 28;
            auto rot = Quat::axis(up, a);
            Vec normal = rot.rotate(forward);
            add(Shape::Box, normal * 3.6f + up * 1.2f, {.83f, .08f, 4.1f}, 0x263649, Surface::Wall,
                rot, false);
            if (i % 2 == 1)
                add(Shape::Box, normal * 3.54f + up * .72f, {.016f, .015f, 2.1f}, 0x475f79,
                    Surface::Lamp, rot, false);
            add(Shape::Box, normal * 3.54f - up * .32f, {.81f, .016f, .009f}, 0x496276,
                Surface::Lamp, rot, false);
            add(Shape::Box, normal * 3.54f + up * 2.f, {.81f, .020f, .055f}, 0xa1bccf,
                Surface::Lamp, rot, false);
        }
        add(Shape::Box, {0, 0, 3.25f}, {15, 15, .15f}, 0x42566b, Surface::Wall, {}, false);
    }
    void table() {
        soft({0, 0, -.052f}, {.89f, .628f, .084f}, black, Surface::Rubber);
        soft({0, 0, -.015f}, {.878f, .62f, .024f}, steel, Surface::Metal);
        box({0, 0, -.004f}, {.86f, .604f, .008f}, 0xafc0ce, Surface::Bench);
        for (float x : {-.364f, .364f})
            for (float y : {-.232f, .232f}) {
                soft({x, y, -.433f}, {.078f, .078f, .70f}, graphite, Surface::Metal);
                soft({x, y, -.76f}, {.10f, .10f, .078f}, black, Surface::Rubber);
                rod({x, y, .0002f}, up, .009f, .0006f, slate);
            }
        for (int j = -16; j <= 16; ++j) {
            float x = .025f * j;
            float d = j % 4 == 0 ? .011f : .005f;
            box({x, -.28f, .0004f}, {.0012f, d, .0006f}, slate, Surface::Mark);
        }
        for (int s : {-1, 1}) {
            box({s * .44f, 0, -.043f}, {.002f, .473f, .004f}, cyan, Surface::Lamp);
            soft({s * .39f, -.308f, -.05f}, {.074f, .011f, .028f}, slate, Surface::Rubber);
            for (int i = 0; i < 5; ++i)
                box({s * .39f + (i - 2) * .011f, -.315f, -.05f}, {.006f, .002f, .015f},
                    i == 0 ? cyan : black, Surface::Mark);
        }
    }
    void target(Vec center, unsigned c) {
        Vec p{center.x, center.y, .00045f};
        for (int a : {-1, 1})
            for (int b : {-1, 1}) {
                Vec edge = p + Vec{a * .05f, b * .05f, 0};
                box(edge - right * (a * .012f), {.027f, .004f, .0008f}, c, Surface::Lamp);
                box(edge - forward * (b * .012f), {.004f, .027f, .0008f}, c, Surface::Lamp);
            }
        box(p, {.018f, .002f, .0006f}, c, Surface::Mark);
        box(p, {.002f, .018f, .0006f}, c, Surface::Mark);
    }
    void block(Pose p) {
        soft(p.p, {.05f, .05f, .05f}, 0xff8724, Surface::Block, p.r);
        for (int s : {-1, 1}) {
            box(p.point({0, .02505f * s, 0}), {.021f, .0002f, .012f}, 0xd4520b, Surface::Paint,
                p.r);
            for (int k = -1; k < 2; k++) {
                auto ink = p.r * Quat::axis(forward, .32f);
                box(p.point({k * .005f, .02523f * s, 0}), {.0024f, .0002f, .007f}, 0xffe6ad,
                    Surface::Mark, ink);
            }
        }
        box(p.point({0, 0, .02506f}), {.021f, .021f, .0002f}, 0xffd787, Surface::Mark, p.r);
        box(p.point({0, 0, .02520f}), {.015f, .015f, .0002f}, 0xf47812, Surface::Mark, p.r);
        box(p.point({0, 0, .02533f}), {.006f, .006f, .0002f}, 0xffe8bb, Surface::Mark, p.r);
    }
    void pivot(Vec p, Vec axis, float d, unsigned accent, bool selected) {
        rod(p, axis, d, .073f, graphite, Surface::Rubber);
        for (float s : {-1.f, 1.f}) {
            auto a = axis * s;
            rod(p + a * .035f, a, d * .96f, .014f, pearl, Surface::Paint);
            rod(p + a * .043f, a, d * .78f, .004f, slate);
            rod(p + a * .045f, a, d * .62f, .004f, accent, Surface::Paint);
            rod(p + a * .048f, a, d * .37f, .003f, black);
            rod(p + a * .05f, a, d * .16f, .002f, selected ? cyan : steel, Surface::Lamp);
            Vec tangent = up.cross(a).normalized();
            for (int k = 0; k < 4; ++k) {
                float angle = pi * (.25f + .5f * k);
                Vec u = up * std::cos(angle) + tangent * std::sin(angle);
                rod(p + a * .0453f + u * (.342f * d), a, .0044f, .0013f, steel);
            }
        }
    }
    void link(Vec start, Vec end, Vec axis, float d, unsigned c) {
        Vec mid = (start + end) * .5f, delta = end - start;
        Quat q = Quat::fromZ(delta);
        float l = delta.norm();
        soft(mid, {d, d, l}, pearl, Surface::Paint, q);
        for (int side : {-1, 1}) {
            Vec p = mid + axis * (side * d * .477f);
            soft(p, {.014f, .023f, l * .59f}, graphite, Surface::Rubber, q);
            soft(p + axis * (side * .004f), {.012f, .015f, l * .47f}, c, Surface::Paint, q);
        }
        rod(mid + delta * .29f, delta, d * 1.04f, .013f, steel);
        rod(mid + delta * .24f, delta, d * 1.02f, .009f, c, Surface::Paint);
        Vec lift = axis.cross(delta).normalized();
        Vec last = start;
        for (int j = 1; j <= 12; ++j) {
            float f = j / 12.f;
            Vec pt = lerp(start, end, f) - lift * (.058f * std::sin(f * pi));
            line(last, pt, .0085f, black, Surface::Rubber);
            last = pt;
        }
    }
    void machine(const Robot& r, int i, const Arm& a, bool selected) {
        auto k = forwardKinematics(r, i, a);
        const auto c = r.color;
        if (r.architecture == Mechanism::Articulated) {
            Vec base{r.base[i].x, r.base[i].y, 0};
            rod(base + up * .010f, up, .159f, .020f, graphite);
            rod(base + up * .022f, up, .13f, .012f, steel);
            rod(base + up * .036f, up, .124f, .016f, c, Surface::Paint);
            rod(base + up * .055f, up, .113f, .029f, pearl, Surface::Paint);
            rod(base + up * .071f, up, .114f, .0045f, selected ? cyan : slate, Surface::Lamp);
            rod(base + up * .078f, up, .107f, .008f, black);
            for (int j = 0; j < 8; ++j) {
                float t = 2 * pi * j / 8;
                rod(base + Vec{std::cos(t) * .071f, std::sin(t) * .071f, .021f}, up, .007f, .004f,
                    steel);
            }
            soft(lerp(base + up * .081f, k.base, .5f), {.079f, .081f, k.base.z - .06f}, pearl,
                 Surface::Paint, k.yaw);
            Vec axis = k.yaw.rotate(right);
            link(k.base, k.elbow, axis, .057f, c);
            link(k.elbow, k.wrist, axis, .047f, c);
            pivot(k.base, axis, .097f, c, selected);
            pivot(k.elbow, axis, .084f, c, selected);
            pivot(k.wrist, axis, .064f, c, selected);
        } else {
            for (int sign : {-1, 1}) {
                float x = .36f * sign;
                for (float y : {-.216f, .216f}) {
                    soft({x, y, .018f}, {.082f, .082f, .036f}, black);
                    soft({x, y, .227f}, {.044f, .05f, .438f}, pearl);
                    soft({x, y - .024f, .24f}, {.01f, .004f, .385f}, slate);
                }
                soft({x, 0, .45f}, {.061f, .498f, .045f}, steel, Surface::Metal);
                line({x, -.23f, .476f}, {x, .23f, .476f}, .012f, slate, Surface::Metal);
                soft({x, k.base.y, .469f}, {.075f, .087f, .065f}, c);
            }
            soft({0, k.base.y, .46f}, {.72f, .036f, .041f}, pearl);
            line({-.35f, k.base.y - .025f, .46f}, {.35f, k.base.y - .025f, .46f}, .015f, slate,
                 Surface::Metal);
            soft(k.base, {.095f, .079f, .071f}, c);
            line(k.wrist, k.wrist + up * .344f, .036f, steel, Surface::Metal);
            soft(k.wrist + up * .344f, {.052f, .052f, .031f}, black);
        }
        auto tip = k.tcp;
        rod(tip.point({0, 0, r.tool - .03f}), tip.r.rotate(up), .050f, .033f, steel);
        soft(tip.point({0, 0, .065f}), {.121f, .046f, .027f}, graphite, Surface::Rubber, tip.r);
        soft(tip.point({0, -.022f, .067f}), {.085f, .003f, .014f}, black, Surface::Rubber, tip.r);
        soft(tip.point({0, -.024f, .067f}), {.035f, .003f, .004f}, a.holding() ? lime : amber,
             Surface::Lamp, tip.r);
        for (int j = 0; j < 2; ++j) {
            Vec finger = k.finger(a, j);
            auto f = [&](float x, float y, float z) { return finger + tip.r.rotate({x, y, z}); };
            float sign = j ? 1.f : -1.f;
            soft(f(0, 0, .046f), {.024f, .038f, .015f}, steel, Surface::Metal, tip.r);
            soft(f(sign * .001f, 0, .015f), {.010f, .038f, .072f}, black, Surface::Rubber, tip.r);
            soft(f(sign * -.005f, 0, 0), {.002f, .038f, .042f}, a.normal[j] > .01f ? lime : slate,
                 Surface::Rubber, tip.r);
            soft(f(sign * .0061f, 0, .009f), {.001f, .02f, .027f}, c, Surface::Paint, tip.r);
            for (int v : {-1, 1})
                rod(f(sign * .001f, -.0192f, .016f + .010f * v), tip.r.rotate(forward), .003f,
                    .001f, steel);
        }
    }
    void draw(const Workcell& a, const Cursor& cursor, Vec pointer = {}, bool laser = false) {
        parts.clear();
        background();
        table();
        target(startBlock, 0x42566c);
        target(goal, a.score.success ? lime : 0x04bf9d);
        for (int i = 0; i < a.robot().arms; ++i)
            machine(a.robot(), i, a.state.arms[i], i == a.active);
        block(a.state.cube);
        if (a.mode != Mode::Demo && !a.replay) {
            auto tcp = forwardKinematics(a.robot(), a.active, a.state.arms[a.active]).tcp;
            auto c = a.limited ? amber : a.engaged ? cyan : steel;
            Vec p = tcp.p;
            for (int i = 0; i < 10; ++i) {
                float t = (i + .5f) * .1f;
                box({p.x, p.y, p.z * t}, {.0012f, .0012f, .042f * p.z}, c, Surface::Lamp);
            }
            rod({p.x, p.y, .001f}, up, .013f, .001f, c, Surface::Lamp);
        }
        if (cursor.visible) {
            if (laser)
                line(pointer, cursor.point, .0014f, cyan);
            orb(cursor.point, .009f, cyan, Surface::Lamp);
            if (cursor.dwell > 0) {
                for (int j = 0; j < int(cursor.dwell * 24); ++j) {
                    float t = 2 * pi * j / 24;
                    orb(cursor.point + Vec{std::sin(t) * .009f, 0, std::cos(t) * .009f}, .0022f,
                        white, Surface::Lamp);
                }
            }
        }
    }
};
} // namespace pr
