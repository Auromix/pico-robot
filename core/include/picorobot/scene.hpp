#pragma once
#include "interactor.hpp"

namespace pr {
enum class Shape { Box, Rounded, Tube, Orb, Count };
struct Part {
    Shape shape;
    Pose pose;
    Vec size;
    unsigned color;
};
struct Scene {
    static constexpr unsigned pearl = 0xdfeee8, teal = 0x36d5b9, honey = 0xff9d40;
    std::vector<Part> parts;
    void beam(Vec a, Vec b, float width, unsigned color) {
        Vec d = b - a;
        if (d.norm() < .0001f)
            return;
        parts.push_back(
            {Shape::Box, {(a + b) * .5f, Quat::fromZ(d)}, {width, width, d.norm()}, color});
    }
    void dot(Vec p, float d, unsigned color) {
        parts.push_back({Shape::Orb, {p, {}}, {d, d, d}, color});
    }
    void outline(Pose pose, Vec size, unsigned color, float line = .0035f) {
        auto point = [&](int i) {
            return pose.point(
                Vec{i & 1 ? size.x : -size.x, i & 2 ? size.y : -size.y, i & 4 ? size.z : -size.z} *
                .5f);
        };
        for (int i = 0; i < 8; ++i)
            for (int j : {1, 2, 4})
                if (!(i & j))
                    beam(point(i), point(i | j), line, color);
    }
    void overlay(const Interactor& op) {
        const auto& c = op.cell;
        if (op.laser) {
            auto color = op.hover || op.menu.pointing >= 0 ? teal : pearl;
            auto end = op.cursor + (op.head.p - op.cursor).normalized() * .0055f;
            beam(op.ray.from, end, .0016f, color);
            dot(end, bounded((op.head.p - end).norm() * .014f, .009f, .036f), color);
        }
        for (int h = 0; h < 2; ++h) {
            auto& hand = op.hands[h];
            if (hand.fingers) {
                for (int j = 2; j < 26; ++j) {
                    int prev = (j == 2 || j == 6 || j == 11 || j == 16 || j == 21) ? 1 : j - 1;
                    if ((hand.visible & (1u << j)) && (hand.visible & (1u << prev)))
                        beam(hand.skeleton[prev], hand.skeleton[j], .0056f,
                             hand.pinch ? teal : pearl);
                }
                dot(hand.hand, .011f, hand.pinch ? teal : pearl);
            } else if (hand.gripValid && hand.aimValid) {
                dot(hand.grip, .025f, pearl);
                beam(hand.grip, hand.aim.p, .009f, teal);
            }
        }
        auto& e = c.editor;
        if (e.editing && e.selected >= 0) {
            auto& item = c.world().items[e.selected];
            bool moving = e.preview;
            int a = moving ? e.candidate.area : e.draft[e.selected].area;
            auto& patch = c.world().patch(e.selected, a);
            outline({patch.center + up * .002f, {}}, {patch.width, patch.depth, .0005f}, teal);
            auto color = e.invalid ? honey : teal;
            outline(moving ? e.candidate.pose : e.draft[e.selected].pose,
                    item.size + Vec{.008f, .008f, .008f}, color);
        } else if (op.drag == Drag::Tool || op.drag == Drag::Joint) {
            Arm goal;
            if (solve(c.robot(), c.arm, c.goal(), goal)) {
                auto tcp = forwardKinematics(c.robot(), c.arm, goal).tcp;
                beam(tcp.p, tcp.point({.061f, 0, 0}), .003f, 0xff7966);
                beam(tcp.p, tcp.point({0, .061f, 0}), .003f, teal);
                beam(tcp.p, tcp.point({0, 0, .061f}), .003f, 0x50a6fe);
            }
        }
    }
};
} // namespace pr
