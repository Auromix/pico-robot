#pragma once
#include "tracking.hpp"

namespace headset {
struct Operator {
    Workcell cell;
    Cursor cursor;
    Pose origin{};
    Vec pointer{};
    bool laser = false, centered = false, primary = false, secondary = false;
    int source = 1;
    void center(Pose head) {
        Vec f = head.r.rotate(forward);
        float yaw = std::atan2(-f.x, f.y);
        origin.r = Quat::axis(up, yaw);
        origin.p = head.p + origin.r.rotate({0, .94f, -.33f});
        centered = true;
        cursor.reset();
        cell.act(Action::Center, now());
    }
    void action(Action a, double timestamp) {
        if (a == Action::Center)
            centered = false;
        cell.act(a, timestamp);
        if (a != Action::None)
            PRLOG("Action %d robot=%s mode=%d host=%d", int(a), cell.robot().id.data(),
                  int(cell.mode), cell.host);
    }
    void update(const Observations& o, bool focused, float dt) {
        double time = now();
        auto h = fromXR(o.head.pose);
        bool valid = usable(o.head.flags);
        if (!valid) {
            h = fromXR(o.eyes[0].pose);
            h.p = lerp(h.p, fromXR(o.eyes[1].pose.position), .5f);
            valid = (o.viewFlags & XR_VIEW_STATE_POSITION_VALID_BIT) &&
                    (o.viewFlags & XR_VIEW_STATE_ORIENTATION_VALID_BIT);
        }
        if (!centered && valid)
            center(h);
        if (!focused || !valid) {
            cursor.reset();
            laser = false;
            if (cell.engaged)
                cell.suspend();
            return;
        }
        Pose local = origin.inverse();
        Pose head = local * h;
        auto available = [&](int i) {
            auto& d = o.device[i];
            return usable(d.aim.flags) || d.handPose();
        };
        if (!available(source))
            source = 1 - source;
        auto& other = o.device[1 - source];
        if (!cell.engaged && available(1 - source) &&
            (other.trigger > .60f || other.squeeze > .6f || other.pinch) &&
            o.device[source].trigger < .3f && !o.device[source].pinch)
            source = 1 - source;
        auto& d = o.device[source];
        bool has = available(source);
        bool bare = has && d.handPose() && !d.squeezeActive;
        bool activeAim = usable(d.aim.flags);
        Pose aim = activeAim ? local * fromXR(d.aim.pose) : head;
        pointer = aim.p;
        Vec dir = aim.r.rotate(forward);
        if (!activeAim && bare) {
            pointer = local.point(d.handPosition());
            Vec shoulder = head.point({source == 1 ? .155f : -.155f, 0, -.16f});
            dir = (pointer - shoulder).normalized();
        }
        laser = has;
        bool press = has && (d.trigger > .58f || d.pinch);
        bool gripDown = d.squeezeActive && d.squeeze > .55f;
        Action clicked = Action::None;
        if (!cell.engaged && !gripDown)
            clicked = cursor.ray(cell, pointer, dir, press, !has, dt);
        else {
            cursor.visible = false;
            cursor.hover = Action::None;
            cursor.dwell = 0;
            cursor.wasPressed = press;
        }
        if (d.primary && !primary)
            clicked = Action::Pause;
        if (d.secondary && !secondary)
            clicked = Action::Reset;
        primary = d.primary;
        secondary = d.secondary;
        if (clicked != Action::None)
            action(clicked, time);
        Input in;
        bool headTracked = tracked(o.head.flags);
        if (bare) {
            in.source = source + 2;
            in.tracked = headTracked;
            in.hand = local.point(d.handPosition());
            in.clutch = d.pinch && (cell.engaged || !cursor.visible);
            // A middle-finger pinch with the other hand drives jaw closure.
            auto& support = o.device[1 - source];
            in.trigger = cell.raw.arms[cell.active].close;
            if (support.handPose()) {
                auto tip = support.joints[XR_HAND_JOINT_MIDDLE_TIP_EXT];
                auto thumb = support.joints[XR_HAND_JOINT_THUMB_TIP_EXT];
                if (tracked(tip.locationFlags))
                    in.trigger = unit(
                        (.055f - (fromXR(tip.pose.position) - fromXR(thumb.pose.position)).norm()) /
                        .035f);
            }
        } else if (tracked(d.grip.flags) && d.squeezeActive) {
            in.source = source;
            in.tracked = headTracked;
            in.hand = local.point(fromXR(d.grip.pose).p);
            in.clutch = gripDown;
            in.trigger = d.trigger;
        }
        cell.update(time, dt, in);
    }
};
} // namespace headset
