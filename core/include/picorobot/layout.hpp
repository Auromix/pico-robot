#pragma once
#include "workcell.hpp"
#include <vector>
namespace pr {
struct Panel {
    Pose pose{};
    float width, height;
    // Atlas pixels use a top-left origin.
    int x, y, w, h;
    Vec point(float u, float v) const {
        return pose.point({(u - .5f) * width, 0, (.5f - v) * height});
    }
};
inline const Panel panels[] = {
    // selector, instruments, controls, task header
    {{{-.494f, .018f, .207f}, Quat::axis(up, .545f)}, .236f, .346f, 0, 0, 560, 820},
    {{{.494f, .018f, .207f}, Quat::axis(up, -.545f)}, .236f, .346f, 560, 0, 560, 820},
    {{{0, -.327f, -.007f}, Quat::axis(right, -.62f)}, .674f, .095f, 0, 820, 1600, 226},
    {{{0, .363f, .541f}, {}}, .765f, .102f, 0, 1046, 1800, 240}};
struct Button {
    int panel;
    float x, y, w, h;
    Action action;
    bool contains(float u, float v) const { return u >= x && v >= y && u < x + w && v < y + h; }
};
inline std::vector<Button> controls(const Workcell& a) {
    std::vector<Button> list;
    if (!a.replay) {
        Action left[] = {Action::Robot, Action::Algorithm, Action::Arm, Action::Backend};
        for (int i = 0; i < 4; ++i)
            list.push_back({0, 30.f, 139.f + 164.f * i, 500.f, 147.f, left[i]});
    } else {
        list.push_back({0, 30, 310, 500, 144, Action::Backward});
        list.push_back({0, 30, 474, 500, 144, Action::Forward});
    }
    if (a.guide && (a.mode == Mode::Manual || a.mode == Mode::Assist) && !a.replay) {
        Action jog[] = {Action::Left, Action::Right, Action::Away,
                        Action::Near, Action::Raise, Action::Lower};
        for (int i = 0; i < 6; ++i)
            list.push_back({1, 30.f + 255 * (i % 2), 200.f + 121 * (i / 2), 245.f, 109.f, jog[i]});
        list.push_back({1, 30, 566, 500, 109, Action::Grip});
    }
    Action bottom[] = {Action::Pause,   Action::Reset,  Action::Guide,
                       Action::Capture, Action::Replay, Action::Language};
    for (int i = 0; i < 6; ++i)
        list.push_back({2, 18.f + i * 261, 16, 254, 194, bottom[i]});
    list.push_back({3, 1480, 28, 292, 184, Action::Center});
    return list;
}
struct Cursor {
    Vec point{};
    bool visible = false;
    Action hover = Action::None;
    float dwell = 0;
    bool latch = false, wasPressed = false;
    void reset() { *this = {}; }
    Action ray(const Workcell& a, Vec origin, Vec direction, bool pressed, bool gaze, float dt) {
        Action hit = Action::None;
        auto list = controls(a);
        float best = 20;
        visible = false;
        for (int j = 0; j < 4; ++j) {
            const auto& p = panels[j];
            auto inv = p.pose.inverse();
            Vec o = inv.point(origin), d = inv.r.rotate(direction);
            if (d.y <= .001f)
                continue;
            float t = -o.y / d.y;
            if (t < 0 || t >= best)
                continue;
            Vec local = o + d * t;
            float u = local.x / p.width + .5f, v = .5f - local.z / p.height;
            if (u < 0 || u > 1 || v < 0 || v > 1)
                continue;
            best = t;
            visible = true;
            point = origin + direction * (t - .004f);
            hit = Action::None;
            for (const auto& b : list)
                if (b.panel == j && b.contains(u * p.w, v * p.h))
                    hit = b.action;
        }
        if (hit != hover) {
            hover = hit;
            dwell = 0;
            latch = false;
        }
        if (gaze && hit != Action::None)
            dwell = unit(dwell + dt / 1.45f);
        else
            dwell = 0;
        bool click = (!wasPressed && pressed) || (gaze && dwell >= 1 && !latch);
        wasPressed = pressed;
        if (click) {
            latch = true;
            return hit;
        }
        return Action::None;
    }
};
} // namespace pr
