// OpenXR EXT hand joints in right-handed tracking space, in metres.
// Adapters provide a sample, the core owns grip and menu gesture rules.
#pragma once
#include "math.hpp"

namespace pr {
struct Wand {
    Pose aim{}, palm{};
    Vec grip{}, hand{};
    std::array<Vec, 26> skeleton{};
    uint32_t visible = 0;
    bool aimValid = false, gripValid = false, fingers = false, pinch = false, palmValid = false,
         palmUp = false;
    float squeeze = 0, trigger = 0;
};

struct HandJoints {
    enum : int {
        Palm = 0,
        Wrist = 1,
        ThumbTip = 5,
        IndexBase = 7,
        IndexTip = 10,
        LittleBase = 22,
        Count = 26
    };
    std::array<Vec, Count> positions{};
    Quat orientation{};
    uint32_t visible = 0;
    void set(int joint, Vec position) {
        if (joint < 0 || joint >= Count)
            return;
        if (!position.valid()) {
            visible &= ~(1u << joint);
            return;
        }
        positions[joint] = position;
        visible |= 1u << joint;
    }
};

// A missing or implausible frame clears the hand without masking a controller.
// The previous pinch bit belongs to this side and must be reset on tracking loss.
inline bool sampleHand(Wand& out, const HandJoints& data, int side, bool held) {
    using J = HandJoints;
    out.fingers = out.pinch = out.palmUp = out.palmValid = false;
    out.visible = 0;
    out.skeleton.fill(Vec{});
    out.palm = {};
    out.hand = {};
    constexpr uint32_t required = (1u << J::Palm) | (1u << J::Wrist) | (1u << J::ThumbTip) |
                                  (1u << J::IndexBase) | (1u << J::IndexTip) |
                                  (1u << J::LittleBase);
    if ((side != 0 && side != 1) || (data.visible & required) != required)
        return false;
    const auto& p = data.positions;
    const Vec wrist = p[J::Wrist];
    if (!wrist.valid())
        return false;
    uint32_t visible = 0;
    for (int j = 0; j < J::Count; ++j)
        if ((data.visible & (1u << j)) && p[j].valid() && (p[j] - wrist).norm() < .36f)
            visible |= 1u << j;
    if ((visible & required) != required)
        return false;
    // Some runtimes report success with zeros while waiting for permission.
    const auto a = p[J::IndexBase] - wrist, b = p[J::LittleBase] - wrist;
    const float span = (a - b).norm(), reach = (p[J::IndexTip] - wrist).norm();
    if (span < .017f || span > .155f || reach < .02f || a.norm() < .02f || b.norm() < .02f)
        return false;
    const Vec normal = a.cross(b).normalized() * (side ? 1.f : -1.f);
    if (normal.norm() < .9f)
        return false;
    out.visible = visible;
    out.skeleton = p;
    out.fingers = true;
    out.hand = (p[J::ThumbTip] + p[J::IndexTip]) * .5f;
    out.palm = {p[J::Palm], data.orientation};
    out.palmValid = out.palm.valid();
    if (!out.palmValid)
        out.palm.r = {};
    out.palmUp = normal.z > .72f && reach > .125f;
    out.pinch = (p[J::ThumbTip] - p[J::IndexTip]).norm() < (held ? .036f : .023f);
    return true;
}
} // namespace pr
