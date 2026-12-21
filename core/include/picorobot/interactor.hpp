#pragma once
#include "dashboard.hpp"
#include "hand.hpp"

namespace pr {
struct Observation {
    Pose head{};
    bool valid = false, tracked = false, floorRelative = false;
    Wand device[2]{};
    BodyInput body{};
};
inline float heading(Quat q) {
    auto f = q.rotate(forward);
    return std::atan2(-f.x, f.y);
}
struct Panel {
    Pose pose{};
    float width{}, height{};
    Vec point(float u, float v) const {
        return pose.point({(u - .5f) * width, 0, (.5f - v) * height});
    }
    float hit(Ray ray, int& x, int& y, int h) const {
        auto inv = pose.inverse();
        Vec p = inv.point(ray.from), d = inv.r.rotate(ray.dir);
        if (d.y <= .001f || p.y >= 0 || width <= 0 || height <= 0)
            return -1;
        float t = -p.y / d.y;
        Vec v = p + d * t;
        float a = .5f + v.x / width, b = .5f - v.z / height;
        if (a < 0 || b < 0 || a >= 1 || b >= 1)
            return -1;
        x = int(a * atlasWidth);
        y = int(b * h);
        return t;
    }
};
struct Pointer {
    bool valid = false, hand = false, down = false;
    Ray ray{};
    Pose pose{};
};
enum class Drag { None, UI, Tool, Joint, Item, Placement };
struct Interactor {
    Workcell cell;
    Menu menu;
    Pose origin{}, head{}, mount{};
    Panel panel{};
    bool centered = false, laser = false, floorRelative = false;
    Ray ray{};
    Vec cursor{};
    Event hover{};
    int source = 1;
    Pointer rig[2]{};
    Wand hands[2]{};
    bool before[2]{}, armed[2]{};
    float palmTime = 0;
    bool recalled = false;
    Drag drag = Drag::None;
    Pose startPose{};
    Target startTarget{};
    Vec startObject{}, offset{};
    float startValue = 0, distance = 0;
    int object = -1;
    double inhibit = 0;
    bool captureHand = false, linkNotice = false;
    void anchorMenu() {
        mount = {head.p, Quat::axis(up, heading(head.r))};
        positionPanel();
    }
    void positionPanel() {
        // Keep the work surface clear of the dock. Anchor once in the room,
        // so turning to inspect an object does not move the controls with it.
        const bool small = menu.small();
        const float width = small ? .562f : .622f;
        const float side = menu.dockRight ? 1.f : -1.f;
        const Vec relative =
            small ? Vec{side * .395f, .925f, -.064f} : Vec{side * .395f, .963f, -.139f};
        float a = std::atan2(-relative.x, relative.y);
        float b = std::atan2(relative.z, std::hypot(relative.x, relative.y));
        panel = {mount * Pose{relative, Quat::axis(up, a) * Quat::axis(right, b)}, width,
                 width * menu.height() / atlasWidth};
    }
    void release(bool commit = false) {
        if (drag == Drag::Placement) {
            if (commit && cell.editor.preview) {
                if (!cell.editor.accept())
                    cell.tell(Note::Occupied);
            } else
                cell.editor.cancelMove();
        }
        if (drag == Drag::Item)
            cell.requested.action = {};
        drag = Drag::None;
        object = -1;
    }
    void resetHands() {
        release();
        armed[0] = armed[1] = before[0] = before[1] = false;
        rig[0] = rig[1] = {};
        hands[0] = hands[1] = {};
        menu.hands = menu.controllers = 0;
        palmTime = 0;
        recalled = false;
        laser = false;
        hover = {};
        menu.pointing = -1;
    }
    void center(Pose trackingHead, double now) {
        auto& a = cell.world().areas[cell.area];
        origin.r = Quat::axis(up, heading(trackingHead.r) - a.yaw);
        origin.p = trackingHead.p - origin.r.rotate(a.eye);
        if (floorRelative)
            origin.p.z = -cell.world().floorZ;
        head = origin.inverse() * trackingHead;
        centered = true;
        resetHands();
        anchorMenu();
        inhibit = now + .18;
    }
    void go(int area) {
        if (area < 0 || area >= cell.world().stops)
            return;
        cell.area = area;
        auto tracked = origin * head;
        center(tracked, cell.clock);
    }
    bool validFloor(Vec eye, Vec destination) const {
        const auto& w = cell.world();
        if (!eye.valid() || !destination.valid() || std::abs(destination.z - w.floorZ) > .055f)
            return false;
        // Resolve the actual support first. Rugs and shallow thresholds may
        // differ from the main floor by a few centimetres.
        Ray down{{destination.x, destination.y, w.floorZ + .065f}, -up};
        float depth = down.obstruction(w, .14f);
        if (depth < .01f || depth > .12f)
            return false;
        Vec ground = down.at(depth);
        constexpr float radius = .185f;
        Ray centre{ground + up * (radius + .04f), up};
        float top = std::max(1.48f, eye.z - ground.z + .10f);
        auto intersects = [&](Pose pose, Vec size) {
            float first = centre.box(pose, size, radius);
            return first >= 0 && first <= top - 2 * radius - .04f;
        };
        for (int i = 0; i < w.obstacleCount; ++i) {
            const auto& b = w.obstacles[i];
            if (intersects(b.pose, b.size))
                return false;
        }
        for (int i = 0; i < w.count; ++i)
            if (intersects(cell.itemPose(i), w.items[i].size))
                return false;
        const auto& assembly = *cell.robot().rig;
        for (int i = 0; i < assembly.mountCount; ++i)
            if (intersects(Pose{assembly.mounts[i].center}, assembly.mounts[i].size))
                return false;
        auto base = assembly.nodes[0].origin.p;
        if (std::hypot(destination.x - base.x, destination.y - base.y) < .57f)
            return false;
        Vec delta{destination.x - eye.x, destination.y - eye.y, 0};
        float length = delta.norm();
        return length < .0001f || Ray{eye, delta / length}.obstruction(w, length) >= length - .04f;
    }
    // Keyboard preview only. HMD locomotion uses the user's tracked movement
    // and explicit destinations. Both paths check the same room colliders.
    bool movePreview(Vec input, float elapsed) {
        if (!centered || floorRelative || drag != Drag::None || !input.valid() ||
            !std::isfinite(elapsed) || elapsed <= 0 || input.norm() < .0001f)
            return false;
        Vec motion =
            Quat::axis(up, heading(head.r)).rotate(limit(input, 1.f)) * std::min(.05f, elapsed);
        Vec next = head.p + motion;
        float floor = cell.world().floorZ;
        next.z = bounded(next.z, floor + .54f, floor + 2.06f);
        if (!validFloor(head.p, {next.x, next.y, floor}))
            return false;
        const auto delta = next - head.p;
        if (delta.norm() < .0001f || Ray{head.p, delta.normalized()}.obstruction(
                                         cell.world(), delta.norm() + .05f) < delta.norm() + .04f)
            return false;
        origin.p += origin.r.rotate(-delta);
        head.p = next;
        anchorMenu();
        return true;
    }
    bool teleport() {
        float d = ray.obstruction(cell.world());
        Vec p = ray.at(d);
        float floor = cell.world().floorZ;
        if (d >= 8 || std::abs(p.z - floor) > .055f || !validFloor(head.p, p)) {
            cell.tell(Note::Occupied);
            return false;
        }
        Vec next = {p.x, p.y, head.p.z};
        origin.p += origin.r.rotate(head.p - next);
        head.p = next;
        menu.show(Page::Dock);
        anchorMenu();
        return true;
    }
    bool stepTarget(int sign) {
        if (cell.goal().space == Space::Joint) {
            auto& j = cell.robot().rig->chains[cell.arm].joints[cell.axis];
            return cell.delta(cell.axis, sign * (j.slide ? .01f : pi / 90));
        }
        int i = menu.coordinate;
        auto v = i % 3 == 0 ? right : i % 3 == 1 ? forward : up;
        return i < 3 ? cell.nudge(v * (.01f * sign))
                     : cell.nudge({}, Quat::axis(v, sign * pi / 90));
    }
    bool action(Event event, double now) {
        if (!event)
            return false;
        cell.clock = now;
        auto& e = cell.editor;
        int n = event.arg;
        if (event.act != Action::Drive && event.act != Action::Release &&
            event.act != Action::Play && event.act != Action::Single &&
            event.act != Action::Language && event.act != Action::Page)
            cell.requested.action = {};
        const auto& w = cell.world();
        auto setPage = [&](Page p) {
            menu.show(p);
            positionPanel();
        };
        auto moved = [&](bool ok) {
            cell.tell(ok ? Note::None : Note::Occupied);
            return ok;
        };
        switch (event.act) {
        case Action::None:
            return false;
        case Action::Page: {
            if (n == -1 || n == -2) {
                menu.scroll = std::max(0, menu.scroll + (n == -1 ? -1 : 1));
                break;
            }
            if (n < 0 || n > int(Page::Hidden))
                return false;
            Page p = Page(n);
            bool draft = p == Page::Assets || p == Page::Edit || p == Page::Transfer;
            if (e.editing != draft || (p == Page::Transfer && e.selected < 0))
                return false;
            setPage(p == menu.page && !draft ? Page::Dock : p);
            break;
        }
        case Action::Hide:
            if (!e.editing)
                setPage(Page::Hidden);
            break;
        case Action::Play: {
            if (!cell.run(cell.paused))
                return false;
            if (!cell.paused && cell.mode != Mode::Direct)
                setPage(Page::Dock);
            break;
        }
        case Action::Single:
            return cell.single();
        case Action::Reset:
            return !e.editing && cell.reset();
        case Action::Center:
            center(origin * head, now);
            setPage(Page::Dock);
            break;
        case Action::DockSide:
            if (e.editing || menu.page != Page::Help)
                return false;
            menu.dockRight = !menu.dockRight;
            anchorMenu();
            inhibit = now + .18;
            break;
        case Action::Language:
            cell.english = !cell.english;
            break;
        case Action::Robot: {
            if (!cell.selectRobot(n))
                return false;
            menu.mechanism = -1;
            go(cell.world().initial);
            break;
        }
        case Action::Arm:
            return cell.chooseArm(n);
        case Action::Local:
            return !cell.host || cell.chooseHost(false);
        case Action::Remote:
            return cell.host || cell.chooseHost(true);
        case Action::Reconnect:
            return cell.host && cell.chooseHost(true);
        case Action::Manual:
            return cell.algorithm(Mode::Direct) && cell.chooseSpace(Space::Tool);
        case Action::Demo:
            if (!menu.small() || menu.walk || !cell.paused || cell.custom ||
                cell.mode != Mode::Direct || cell.area != w.initial || !cell.available())
                return false;
            return cell.algorithm(Mode::Lift) && cell.run(true);
        case Action::EndDemo:
            if (cell.mode != Mode::Lift || !cell.available())
                return false;
            cell.run(false);
            cell.manual();
            return true;
        case Action::Algorithm:
            cell.hold();
            if (!cell.algorithm(Mode::Lift))
                return false;
            go(w.initial);
            break;
        case Action::Trim:
            return menu.body && cell.algorithm(Mode::Trim);
        case Action::Plugin:
            cell.hold();
            return cell.algorithm(Mode::Host);
        case Action::Grip:
            return cell.grip(n < 0 ? 1.f - std::round(cell.goal().close) : float(n));
        case Action::Space:
            return cell.chooseSpace(n ? Space::Joint : Space::Tool);
        case Action::Axis:
            if (cell.goal().space == Space::Tool)
                menu.coordinate = std::clamp(n, 0, 5);
            else
                cell.axis = std::clamp(n, 0, cell.robot().dof(cell.arm) - 1);
            break;
        case Action::Delta:
            return stepTarget(n);
        case Action::Home:
            return cell.set(home(cell.robot()).arms[cell.arm]);
        case Action::Walk:
            menu.walk = !menu.walk;
            break;
        case Action::Place:
            go(n);
            setPage(Page::Dock);
            break;
        case Action::World:
            if (!cell.selectWorld(n))
                return false;
            menu.mechanism = -1;
            go(cell.world().initial);
            setPage(Page::Places);
            break;
        case Action::Edit:
            if (!cell.edit())
                return false;
            setPage(Page::Edit);
            break;
        case Action::Cancel:
        case Action::Save:
            if (!cell.finishEdit(event.act == Action::Save))
                return false;
            setPage(Page::Places);
            break;
        case Action::Select:
            if (!e.pick(w, n))
                return false;
            go(e.draft[n].area);
            setPage(Page::Edit);
            break;
        case Action::Decoration:
            if (!e.toggleDecoration(w))
                return false;
            cell.tell(Note::None);
            break;
        case Action::Rotate:
            return moved(e.nudge(w, {}, n * pi / 12));
        case Action::Move: {
            auto d = n == 0 ? -right : n == 1 ? right : n == 2 ? forward : -forward;
            return moved(e.nudge(w, mount.r.rotate(d) * .03f));
        }
        case Action::Undo:
        case Action::Redo: {
            if (!e.undo(event.act == Action::Redo))
                return false;
            if (e.selected >= 0 && e.draft[e.selected].area != cell.area)
                go(e.draft[e.selected].area);
            break;
        }
        case Action::Restore:
            e.restore(w);
            cell.tell(Note::Restored);
            if (e.selected >= 0)
                go(e.draft[e.selected].area);
            break;
        case Action::Transfer:
            if (!e.sendTo(w, n)) {
                cell.tell(Note::NoSpace);
                return false;
            }
            go(n);
            setPage(Page::Edit);
            break;
        case Action::Mechanism:
            if (n < 0 || n >= w.count || !w.items[n].driven())
                return false;
            menu.mechanism = n;
            menu.scroll = 0;
            go(w.items[n].area);
            break;
        case Action::Drive: {
            int i = menu.mechanism;
            if (i < 0 || i >= w.count || !w.items[i].driven() || !cell.available())
                return false;
            const auto& item = w.items[i];
            if (n < -1 || n > 1 || (n < 0 && item.lo >= 0) || (n > 0 && item.hi <= 0))
                return false;
            if (cell.mode != Mode::Direct || cell.custom)
                cell.manual();
            float limit = n < 0 ? item.lo : n > 0 ? item.hi : 0.f;
            cell.requested.action = {i, limit * .78f, {}};
            return cell.run(true);
        }
        case Action::Release:
            cell.requested.action = {};
            break;
        case Action::Track:
            if (cell.mode == Mode::Trim)
                cell.stopInput();
            menu.body = !menu.body;
            cell.body = BodyInput{};
            break;
        case Action::Scale:
            menu.speed = (menu.speed + 1) % 3;
            break;
        }
        return true;
    }
    Pointer measure(const Wand& d, int side, float elapsed) {
        Pointer pointer;
        bool held = before[side];
        bool keep = drag != Drag::None && source == side;
        if (d.fingers &&
            (keep ? captureHand : !(d.aimValid && (d.trigger > .03f || d.squeeze > .03f)))) {
            pointer.valid = pointer.hand = true;
            pointer.down = d.pinch;
            pointer.pose = {d.hand, d.palmValid ? d.palm.r : Quat{}};
            Quat yaw = Quat::axis(up, heading(head.r));
            Vec shoulder = head.p + yaw.rotate({side ? .157f : -.157f, -.042f, -.164f});
            auto direction = (d.hand - shoulder).normalized();
            if (direction.norm() < .7f || !pointer.pose.valid())
                return {};
            pointer.ray = {d.hand, direction};
        } else if (d.aimValid && (!keep || !captureHand)) {
            pointer.valid = d.aim.valid();
            pointer.down = d.trigger > (held ? .34f : .58f);
            pointer.pose = d.aim;
            pointer.pose.p = d.gripValid ? d.grip : d.aim.p;
            pointer.ray = {d.aim.p, d.aim.r.rotate(forward)};
        }
        auto& old = rig[side];
        if (pointer.valid && old.valid && old.hand == pointer.hand) {
            float a = 1.f - std::exp(-elapsed * (pointer.hand ? 29.f : 56.f));
            pointer.ray.dir = lerp(old.ray.dir, pointer.ray.dir, a).normalized();
            pointer.ray.from = lerp(old.ray.from, pointer.ray.from, a);
        }
        return pointer;
    }
    int pick(float& depth) const {
        int result = -1;
        auto& w = cell.world();
        for (int i = 0; i < w.count; ++i) {
            const Item& obj = w.items[i];
            if (!obj.movable() && (cell.editor.editing || !obj.driven()))
                continue;
            float k = ray.box(cell.itemPose(i), obj.size, .015f);
            if (k >= 0 && k < depth) {
                depth = k;
                result = i;
            }
        }
        return result;
    }
    void start(int index, float t) {
        auto& e = cell.editor;
        const auto& w = cell.world();
        auto& p = rig[source];
        startPose = p.pose;
        captureHand = p.hand;
        distance = t;
        if (menu.walk) {
            teleport();
            drag = Drag::UI;
            return;
        }
        if (e.editing) {
            if (index >= 0)
                e.pick(w, index);
            if (e.selected < 0)
                return;
            int i = e.selected;
            menu.show(Page::Edit);
            positionPanel();
            auto& row = e.draft[i];
            auto d = ray.plane(w.patch(i, row.area).center.z);
            offset = index >= 0 && d > 0 ? row.pose.p - ray.at(d) : Vec{};
            drag = Drag::Placement;
            return;
        }
        if (!cell.available() || cell.paused)
            return;
        if (index >= 0) {
            const auto& obj = w.items[index];
            auto& body = cell.state.objects[index];
            object = index;
            startObject = body.pose.p;
            startValue = body.value;
            offset = startObject - ray.at(t);
            drag = Drag::Item;
            if (obj.driven())
                menu.mechanism = index;
            return;
        }
        if (cell.mode != Mode::Direct || cell.custom)
            return;
        startTarget = cell.goal();
        drag = startTarget.space == Space::Tool ? Drag::Tool : Drag::Joint;
    }
    void move() {
        const auto& p = rig[source];
        auto& e = cell.editor;
        const auto& w = cell.world();
        Vec drift = (p.pose.p - startPose.p) * ((menu.speed + 1) * .5f);
        Quat q = p.pose.r * startPose.r.inverse();
        if (drag == Drag::Placement) {
            int i = e.selected;
            float best = 9;
            int area = -1;
            Vec point{};
            for (int j = 0; j < w.stops; ++j) {
                const auto& a = w.patch(i, j);
                float k = ray.plane(a.center.z);
                if (k <= 0 || k >= best || !inside(a, ray.at(k)))
                    continue;
                best = k;
                point = ray.at(k);
                area = j;
            }
            if (area < 0 || ray.obstruction(w, best) < best - .035f) {
                e.preview = false;
                e.invalid = true;
                return;
            }
            e.propose(w, area, point + offset, e.draft[i].yaw);
        } else if (drag == Drag::Item) {
            const auto& item = w.items[object];
            if (item.movable()) {
                float length = bounded(distance + drift.dot(ray.dir) * 1.45f, .025f, 5.f);
                auto dest = ray.at(length) + offset;
                cell.requested.action = {object, 0, dest};
                cursor = dest;
            } else {
                auto axis = item.base.r.rotate(item.axis);
                float value = startValue;
                if (item.motion == Constraint::Slide)
                    value += drift.dot(axis) * 1.5f;
                else {
                    Vec radius = startObject - item.base.point(item.pivot);
                    Vec tangent = axis.cross(radius);
                    value += tangent.norm() > .04f
                                 ? drift.dot(tangent.normalized()) * 5.8f
                                 : (q.xyz().dot(axis) * (q.w < 0 ? -2.f : 2.f) + drift.z * 5.6f);
                }
                cell.requested.action = {object, bounded(value, item.lo, item.hi), {}};
                cursor = cell.itemPose(object).p;
            }
        } else if (drag == Drag::Tool || drag == Drag::Joint) {
            Target next = startTarget;
            next.close = cell.goal().close;
            if (drag == Drag::Tool) {
                next.p += drift;
                next.r = q * startTarget.r;
            } else {
                int j = cell.axis;
                bool slide = cell.robot().rig->chains[cell.arm].joints[j].slide;
                auto r = cell.robot().limitAt(cell.arm, j);
                next.joints[j] =
                    bounded(next.joints[j] + drift.z * (slide ? 1.f : 4.6f), r.low, r.high);
            }
            cell.set(next);
        }
    }

    Event update(const Observation& input, bool focus, float elapsed, double now) {
        cell.clock = now;
        if (!focus || !input.valid || !input.tracked || !input.head.valid()) {
            // A paused cell can still have a queued single step or an armed policy.
            if (!cell.paused || cell.budget || cell.mode != Mode::Direct || cell.custom)
                cell.stopInput();
            resetHands();
            cell.body = BodyInput{};
            if (focus)
                cell.update(now, 0);
            return {};
        }
        bool grounded = input.floorRelative &&
                        (floorRelative || (input.head.p.z > .27f && input.head.p.z < 2.6f));
        if (!centered || grounded != floorRelative) {
            if (centered)
                cell.stopInput();
            floorRelative = grounded;
            center(input.head, now);
        }
        Pose inv = origin.inverse();
        head = inv * input.head;
        cell.body = BodyInput{};
        if (menu.body) {
            for (int k = 0; k < BodyInput::Count; ++k)
                if (input.body.valid(k) && input.body.poses[k].valid()) {
                    cell.body.mask |= 1u << k;
                    cell.body.poses[k] = inv * input.body.poses[k];
                }
        }
        bool press[2]{}, recall = false;
        menu.hands = menu.controllers = 0;
        for (int i = 0; i < 2; ++i) {
            auto& d = hands[i];
            d = input.device[i];
            if (d.fingers) {
                d.hand = inv.point(d.hand);
                d.palm = inv * d.palm;
                for (int j = 0; j < 26; ++j)
                    if (d.visible & (1u << j))
                        d.skeleton[j] = inv.point(d.skeleton[j]);
                menu.hands |= 1u << i;
                if (d.palmUp && !d.pinch)
                    recall = true;
            }
            if (d.aimValid) {
                d.aim = inv * d.aim;
                menu.controllers |= 1u << i;
            }
            if (d.gripValid)
                d.grip = inv.point(d.grip);
            auto point = measure(d, i, elapsed);
            if (!point.valid || point.hand != rig[i].hand)
                armed[i] = false;
            rig[i] = point;
            if (point.valid && !point.down)
                armed[i] = true;
            press[i] = point.valid && point.down && armed[i] && !before[i] && now >= inhibit;
        }
        recall |= (hands[0].gripValid && hands[1].gripValid && hands[0].squeeze > .7f &&
                   hands[1].squeeze > .7f);
        if (recall && (drag == Drag::None || drag == Drag::UI)) {
            palmTime += std::min(elapsed, .05f);
            if (!recalled && palmTime > .61f) {
                if (!cell.editor.editing)
                    menu.show(Page::Dock);
                anchorMenu();
                recalled = true;
                inhibit = now + .25;
            }
        } else {
            palmTime = 0;
            recalled = false;
        }
        if (drag != Drag::None && (!rig[source].valid || rig[source].hand != captureHand)) {
            if (drag != Drag::UI && !cell.editor.editing)
                cell.stopInput();
            release();
        }
        if (drag != Drag::None && !rig[source].down)
            release(true);
        auto uiDepth = [&](int i) {
            int x = 0, y = 0;
            return menu.hidden() || !rig[i].valid ? -1.f
                                                  : panel.hit(rig[i].ray, x, y, menu.height());
        };
        if (drag == Drag::None) {
            if (press[0] || press[1])
                source = press[1] ? 1 : 0;
            else if (!rig[source].valid || (uiDepth(source) < 0 && uiDepth(1 - source) >= 0))
                source = 1 - source;
        }
        laser = rig[source].valid;
        hover = {};
        menu.pointing = -1;
        Event changed{};
        if (laser) {
            auto& p = rig[source];
            ray = p.ray;
            int x = 0, y = 0;
            float ui = menu.hidden() ? -1.f : panel.hit(ray, x, y, menu.height());
            bool over = ui >= 0 && (drag == Drag::None || drag == Drag::UI);
            float depth = over ? ui : ray.obstruction(cell.world(), menu.walk ? 8.f : 4.5f);
            if (!over && (drag == Drag::None || drag == Drag::Item || drag == Drag::Placement) &&
                !menu.walk)
                menu.pointing = pick(depth);
            cursor = ray.at(depth);
            if (over)
                hover = dashboard(cell, menu).hit(x, y);
            if (drag == Drag::None && press[source]) {
                if (over) {
                    // Recentring during the command clears the current pointer.
                    const Event pressed = hover;
                    captureHand = p.hand;
                    if (pressed && action(pressed, now))
                        changed = pressed;
                    drag = Drag::UI;
                } else
                    start(menu.pointing, depth);
            }
            if ((drag == Drag::Tool || drag == Drag::Joint) && press[1 - source])
                cell.grip(cell.goal().close < .5f ? 1.f : 0.f);
            if ((drag == Drag::Tool || drag == Drag::Joint) && !p.hand)
                cell.grip(hands[source].squeeze);
            if (drag != Drag::UI)
                move();
            if (drag == Drag::Tool || drag == Drag::Joint)
                laser = false;
        }
        for (int i = 0; i < 2; ++i)
            before[i] = rig[i].valid && rig[i].down;
        cell.update(now, elapsed);
        // A timeout can stop the simulation while the menu is hidden. Show
        // the notice once, never drop a layout draft or reuse a held pinch.
        if (!cell.linkFailed() || cell.editor.editing)
            linkNotice = false;
        else if (!linkNotice) {
            linkNotice = true;
            resetHands();
            menu.walk = false;
            if (menu.hidden())
                menu.show(Page::Dock);
            anchorMenu();
            inhibit = now + .25;
        }
        return changed;
    }
};
} // namespace pr
