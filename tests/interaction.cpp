#include "trim.hpp"
#include <fstream>
#include <iostream>
#include <limits>
#include <picorobot/scene.hpp>
using namespace pr;
#define REQUIRE(x)                                                                                 \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            std::cerr << __LINE__ << ": " << #x << '\n';                                           \
            return 1;                                                                              \
        }                                                                                          \
    } while (false)

// These tests isolate anatomical input, focus and editor gestures. Dynamics
// have dedicated tests against both real CPU engines.
struct Fixture : Physics {
    State current{};
    const Robot* rig = nullptr;
    bool reset(const Robot& r, const World& w, const Layout& l) override {
        rig = &r;
        return initialise(current, r, w, l);
    }
    const State& state() const override { return current; }
    bool advance(const Command& cmd) override {
        for (int i = 0; i < rig->arms; ++i)
            if (!solve(*rig, i, cmd.arms[i], current.arms[i]))
                return false;
        ++current.step;
        return true;
    }
};

// Test in tracking coordinates before pinch, tracking loss or recall are
// recognised. A pointing sample faces down unless the user turns the palm over.
HandJoints sample(Vec midpoint, int side, float separation, bool upturned = false) {
    using H = HandJoints;
    H j;
    const float sign = (side ? 1.f : -1.f) * (upturned ? 1.f : -1.f);
    Vec origin = midpoint - forward * .161f;
    j.set(H::Wrist, origin);
    j.set(H::Palm, origin + forward * .049f);
    j.set(H::IndexBase, origin + Vec{.032f * sign, .088f, 0});
    j.set(H::LittleBase, origin + Vec{-.034f * sign, .070f, 0});
    j.set(H::ThumbTip, midpoint + right * (.5f * sign * separation));
    j.set(H::IndexTip, midpoint - right * (.5f * sign * separation));
    return j;
}
struct Session {
    Interactor op;
    Fixture physics;
    Observation obs;
    double t = 0;
    Event tick(float dt = .01111111f, bool focus = true) {
        t += dt;
        return op.update(obs, focus, dt, t);
    }
    void wait(int n = 35) {
        for (int i = 0; i < n; ++i)
            tick();
    }
    void aimAt(Vec world, int side, bool down = false) {
        auto& hand = obs.device[side];
        Vec shoulder =
            obs.head.p +
            Quat::axis(up, heading(obs.head.r)).rotate({side ? .157f : -.157f, -.042f, -.164f});
        auto point = shoulder + (op.origin.point(world) - shoulder).normalized() * .266f;
        sampleHand(hand, sample(point, side, down ? .012f : .048f), side, hand.pinch);
    }
    bool press(Event key, int side) {
        auto buttons = dashboard(op.cell, op.menu);
        for (const auto& elem : buttons.elements) {
            if (elem.event != key || elem.style == Style::Disabled)
                continue;
            auto point = op.panel.point(float(elem.rect.cx()) / atlasWidth,
                                        float(elem.rect.cy()) / buttons.height);
            aimAt(point, side);
            wait();
            if (op.hover != key)
                return false;
            aimAt(point, side, true);
            auto got = tick();
            aimAt(point, side, false);
            tick();
            return got == key;
        }
        return false;
    }
};

int main() {
    // OpenXR can return a valid pose while positional tracking is still
    // initializing. Do not anchor a workspace to it or arm a held pinch.
    {
        Session u;
        REQUIRE(u.op.cell.begin(u.physics, 0));
        u.obs.valid = true;
        u.obs.head.p = {.04f, .26f, 1.62f};
        auto& hand = u.obs.device[1];
        REQUIRE(sampleHand(hand, sample({.1f, .6f, 1.35f}, 1, .012f), 1, false));
        u.wait();
        REQUIRE(!u.op.centered && !u.op.armed[1]);
        u.obs.tracked = true;
        u.tick(.015f, false);
        REQUIRE(!u.op.centered && !u.op.armed[1]);
        u.wait();
        REQUIRE(u.op.centered && !u.op.armed[1] && u.op.cell.paused);
        REQUIRE(u.op.cell.state.step == 0 && u.op.drag == Drag::None);
        hand.pinch = false;
        u.wait();
        REQUIRE(u.op.armed[1] && u.op.cell.paused);
    }
    // Check both hands and both dock positions across all room headings.
    // The full panel stays on its own side even at 72 mm eye separation.
    for (int hand : {0, 1}) {
        Session u;
        auto& op = u.op;
        REQUIRE(op.cell.begin(u.physics, 0));
        u.obs.valid = u.obs.tracked = true;
        u.obs.head = {{.17f, .02f, 1.51f}, Quat::axis(up, -.72f)};
        u.wait();
        auto checkPanel = [&]() {
            auto local = op.mount.inverse();
            for (float x : {0.f, 1.f})
                for (float y : {0.f, 1.f})
                    for (float eye : {-.036f, .036f}) {
                        Vec corner = local.point(op.panel.point(x, y)) - right * eye;
                        if (corner.y < .72f || std::abs(corner.x / corner.y) > .90f)
                            return false;
                        float gap = op.menu.small() ? .09f : .048f;
                        if ((op.menu.dockRight ? corner.x : -corner.x) < gap * corner.y)
                            return false;
                    }
            return true;
        };
        REQUIRE(!op.action({Action::DockSide}, u.t));
        for (int pass : {0, 1}) {
            REQUIRE(op.menu.dockRight == bool(pass));
            for (int stop = 0; stop < op.cell.world().stops; ++stop) {
                op.go(stop);
                REQUIRE(checkPanel());
            }
            REQUIRE(u.press({Action::Page, int(Page::Help)}, hand));
            REQUIRE(checkPanel());
            REQUIRE(u.press({Action::DockSide}, hand));
            REQUIRE(checkPanel() && op.menu.dockRight != bool(pass));
            REQUIRE(op.menu.page == Page::Help && op.cell.paused && !op.cell.state.step);
            REQUIRE(u.press({Action::Page, int(Page::Dock)}, hand));
            REQUIRE(checkPanel());
            REQUIRE(u.press({Action::Hide}, hand) && op.menu.hidden());
            u.obs.device[hand].palmUp = true;
            u.wait(80);
            u.obs.device[hand].palmUp = false;
            REQUIRE(op.menu.small() && checkPanel());
        }
    }
    // A queued step can exist while the simulation is paused. Dropping the
    // headset or losing focus must clear it before polling the solver.
    for (int loss = 0; loss < 3; ++loss) {
        Session u;
        auto& c = u.op.cell;
        REQUIRE(c.begin(u.physics, 0));
        u.obs.valid = u.obs.tracked = true;
        u.wait();
        REQUIRE(c.algorithm(Mode::Lift));
        REQUIRE(c.single() && c.budget == 1 && c.paused);
        u.obs.tracked = loss != 0;
        u.obs.valid = loss != 1;
        u.tick(.012f, loss != 2);
        REQUIRE(c.budget == 0 && c.paused && c.state.step == 0 && c.mode == Mode::Direct);
        u.obs.tracked = u.obs.valid = true;
        u.wait();
        REQUIRE(c.state.step == 0 && c.paused);
        REQUIRE(c.single());
        u.tick();
        REQUIRE(c.state.step == 1 && c.paused);
    }
    {
        Session u;
        auto& op = u.op;
        auto& c = op.cell;
        REQUIRE(c.begin(u.physics, 0));
        u.obs.valid = u.obs.tracked = true;
        u.tick();
        c.host = true;
        c.english = true;
        c.paused = false;
        op.menu.show(Page::Hidden);
        c.link.stop(Connection::Phase::Lost);
        c.link.expiredAfter = .284;
        u.tick();
        REQUIRE(c.paused && !c.available() && op.menu.small() && op.linkNotice);
        REQUIRE(message(c) == "Link timed out. Paused.");
        auto offered = [&] {
            auto page = dashboard(c, op.menu);
            return std::any_of(page.elements.begin(), page.elements.end(), [](const Label& el) {
                return el.event.act == Action::Reconnect && el.style != Style::Disabled;
            });
        };
        REQUIRE(offered());
        op.menu.show(Page::Hidden);
        u.wait();
        REQUIRE(op.menu.hidden());
        op.menu.show(Page::Dock);
        c.link.stop(Connection::Phase::Mismatch);
        REQUIRE(!offered());
        c.link.stop(Connection::Phase::Lost);
        REQUIRE(message(c) == "Link lost. Paused.");
        REQUIRE(op.action({Action::Local}, u.t));
        u.tick();
        REQUIRE(c.available() && c.paused && !c.host && !op.linkNotice && !offered());
        REQUIRE(c.edit());
        op.menu.show(Page::Edit);
        c.host = true;
        c.link.stop(Connection::Phase::Lost);
        u.wait();
        REQUIRE(c.editor.editing && op.menu.page == Page::Edit && !op.linkNotice);
    }
    for (int side : {0, 1}) {
        Session u;
        auto& c = u.op.cell;
        REQUIRE(c.begin(u.physics, 0));
        u.obs.valid = u.obs.tracked = true;
        u.tick();
        REQUIRE(u.press({Action::Demo}, side));
        REQUIRE(!c.paused && c.mode == Mode::Lift && c.lift.item == c.world().find("tea"));
        REQUIRE(!u.op.action({Action::Demo}, u.t));
        REQUIRE(u.press({Action::EndDemo}, side) && c.mode == Mode::Direct && c.paused);
        REQUIRE(!u.op.action({Action::EndDemo}, u.t));
        u.op.go(2);
        REQUIRE(!u.op.action({Action::Demo}, u.t));
        REQUIRE(u.press({Action::Edit}, side) && c.editor.editing);
        REQUIRE(u.press({Action::Cancel}, side) && !c.editor.editing);
        REQUIRE(u.op.action({Action::Place, c.world().initial}, u.t));
        for (int i = 0; i < c.world().count; ++i)
            c.state.objects[i].pose.p.x += 5;
        REQUIRE(!u.op.action({Action::Demo}, u.t));
        REQUIRE(c.paused && c.mode == Mode::Direct && c.note == Note::NoObject);
    }
    {
        Session u;
        auto& op = u.op;
        REQUIRE(op.cell.begin(u.physics, 0));
        u.obs.valid = u.obs.tracked = u.obs.floorRelative = true;
        u.obs.head = {{.375f, -.093f, 1.78f}, Quat::axis(up, -.29f)};
        u.tick();
        auto floor = op.cell.world().floorZ;
        REQUIRE(op.floorRelative && std::abs(op.origin.p.z + floor) < .0001f);
        REQUIRE(std::abs(op.head.p.z - floor - 1.78f) < .0001f);
        u.obs.head.p.z = 1.13f;
        u.tick();
        for (int stop = 0; stop < op.cell.world().stops; ++stop) {
            op.go(stop);
            REQUIRE(std::abs(op.head.p.z - floor - 1.13f) < .0001f);
            REQUIRE(!op.movePreview(forward, .01f));
        }
        REQUIRE(op.cell.run(true));
        u.obs.floorRelative = false;
        u.obs.head.p.z = 0;
        u.tick();
        REQUIRE(!op.floorRelative && op.cell.paused && op.cell.mode == Mode::Direct);
        op.go(0);
        Vec eye = op.head.p;
        REQUIRE((eye - op.cell.world().areas[0].eye).norm() < .0001f);
        REQUIRE(op.movePreview(right, .02f));
        REQUIRE((op.head.p - eye - right * .02f).norm() < .0001f);
        u.tick();
        REQUIRE((op.head.p - eye - right * .02f).norm() < .0001f);
        REQUIRE(op.movePreview(-up, .05f));
        REQUIRE(std::abs(op.head.p.z - eye.z + .05f) < .0001f);
        REQUIRE(op.movePreview(up, .05f));
        for (int i = 0; i < 100; ++i)
            op.movePreview(forward, .05f);
        REQUIRE(op.head.p.y > eye.y + .36f && op.head.p.y < -.53f);
        REQUIRE(!op.validFloor(eye, {0, -.1f, floor}));
        REQUIRE(!op.validFloor(eye, {20, 17, floor}));
        REQUIRE(!op.validFloor(eye, {1, -1, floor + 1}));
        op.go(2);
        Vec here = op.head.p;
        REQUIRE(op.movePreview(-forward, .01f));
        REQUIRE((op.head.p - here).norm() > .009f);
    }
    for (int side : {0, 1}) {
        Session u;
        auto& c = u.op.cell;
        REQUIRE(c.begin(u.physics, 0));
        u.obs.valid = u.obs.tracked = true;
        u.obs.head = {{-.19f, -.63f, 1.51f}, Quat::axis(up, .12f)};
        auto click = [&](Action a, int n = 0) { return u.press({a, n}, side); };
        auto page = [&](Page p) { return click(Action::Page, int(p)); };
        u.wait();
        u.obs.body = test::stance({}, u.op.origin);
        REQUIRE(page(Page::Simulation));
        REQUIRE(!click(Action::Trim) && !c.body.mask);
        REQUIRE(page(Page::Control) && page(Page::Devices) && click(Action::Track));
        REQUIRE(u.op.menu.body);
        REQUIRE(page(Page::Simulation));
        for (int i = 0; i < 3; i++) {
            u.obs.body.mask = 7u ^ (1u << i);
            u.tick();
            REQUIRE(!click(Action::Trim));
            u.obs.body = test::stance({}, u.op.origin);
            u.tick();
            REQUIRE(click(Action::Trim) && c.paused);
            REQUIRE(click(Action::Play) && !c.paused);
            u.obs.body.mask &= ~(1u << i);
            u.tick();
            REQUIRE(c.mode == Mode::Direct && c.paused && c.note == Note::Tracking);
            REQUIRE(page(Page::Simulation));
        }
        u.obs.body = test::stance({}, u.op.origin);
        u.tick();
        REQUIRE(click(Action::Trim));
        REQUIRE(click(Action::Play));
        const auto start = test::measured(c, 0);
        const auto base = u.op.origin * Pose{{.51f, -.23f, .08f}, Quat::axis(up, .76f)};
        u.obs.body = test::stance({.005f, .016f, .09f}, base);
        u.wait();
        REQUIRE(c.mode == Mode::Trim && !c.paused);
        REQUIRE((test::measured(c, 0).p - start.p).norm() < .00002f);
        u.obs.body = test::stance({0, .149f, 0}, base);
        u.tick(.01f);
        auto moved = test::measured(c, 0).p - start.p;
        REQUIRE(moved.y > .0005f && moved.norm() < .0011f);
        u.wait(50);
        moved = test::measured(c, 0).p - start.p;
        REQUIRE((moved - pr::forward * .03f).norm() < .00025f);
        REQUIRE(click(Action::Play) && c.paused);
        u.obs.body = test::stance({.048f, .07f, 0}, base);
        REQUIRE(click(Action::Play) && !c.paused);
        u.wait(18);
        REQUIRE((test::measured(c, 0).p - start.p - moved).norm() < .00002f);
        REQUIRE(page(Page::Control) && page(Page::Devices) && click(Action::Track));
        REQUIRE(c.paused && !u.op.menu.body && !c.body.mask && c.mode == Mode::Direct);
    }
    {
        Session u;
        auto& c = u.op.cell;
        REQUIRE(c.begin(u.physics, 0));
        auto start = [&]() {
            c.body = test::stance();
            return c.algorithm(Mode::Trim) && c.run(true);
        };
        for (int i = 0; i < 7; i++) {
            REQUIRE(start());
            if (i == 0)
                c.body.poses[0].r.w = 0;
            if (i == 1)
                c.body.poses[2].p.z = std::numeric_limits<float>::quiet_NaN();
            if (i == 2)
                c.body.poses[1] = c.body.poses[2];
            if (i == 3)
                std::swap(c.body.poses[1], c.body.poses[2]);
            if (i == 4)
                c.body.poses[1].p.x -= .24f;
            if (i == 5)
                c.body.poses[0].p.y = -.18f;
            if (i == 6)
                c.body.poses[2].p.z += .25f;
            c.update(c.clock + .01, .01f);
            REQUIRE(c.paused && c.mode == Mode::Direct && c.note == Note::Tracking && !c.body.mask);
        }
        REQUIRE(start() && c.edit());
        REQUIRE(c.mode == Mode::Direct && c.paused && c.finishEdit(false));
        REQUIRE(start() && c.chooseArm(0));
        REQUIRE(c.mode == Mode::Direct && c.paused);
        REQUIRE(start() && c.chooseSpace(Space::Tool));
        REQUIRE(c.mode == Mode::Direct && c.goal().space == Space::Tool);
    }

    for (int hand = 0; hand < 2; ++hand) {
        Wand wand;
        wand.aimValid = true;
        wand.trigger = .72f;
        auto here = Vec{.16f, .55f, 1.2f};
        auto frame = sample(here, hand, .029f);
        REQUIRE(sampleHand(wand, frame, hand, false));
        REQUIRE(!wand.pinch && !wand.palmUp && (wand.hand - here).norm() < .0001f);
        REQUIRE(sampleHand(wand, sample(here, hand, .021f), hand, false) && wand.pinch);
        REQUIRE(sampleHand(wand, frame, hand, wand.pinch) && wand.pinch);
        REQUIRE(sampleHand(wand, sample(here, hand, .038f), hand, true) && !wand.pinch);
        frame.orientation = {0, 0, 0, 0};
        REQUIRE(sampleHand(wand, frame, hand, false) && !wand.palmValid && wand.palm.valid());
        frame.set(HandJoints::IndexTip, {std::numeric_limits<float>::quiet_NaN(), 1, 1});
        REQUIRE(!sampleHand(wand, frame, hand, true));
        REQUIRE(!wand.pinch && !wand.fingers && wand.visible == 0);
        REQUIRE(wand.aimValid && wand.trigger == .72f);
        frame = sample(here, hand, .02f);
        frame.set(HandJoints::ThumbTip, here + up * .99f);
        REQUIRE(!sampleHand(wand, frame, hand, true));
        frame.positions.fill(Vec{});
        REQUIRE(!sampleHand(wand, frame, hand, false));
        REQUIRE(!sampleHand(wand, sample(here, hand, .03f), -1, false));
        Session u;
        auto& op = u.op;
        auto& cell = op.cell;
        std::string layout;
        REQUIRE(cell.begin(u.physics, 0, {}, [&](const World&, const std::string& bytes) {
            layout = bytes;
            return true;
        }));
        u.obs.valid = u.obs.tracked = true;
        u.obs.head = {{.14f, -.48f, 1.53f}, Quat::axis(up, .49f)};
        u.wait();
        REQUIRE(op.centered && cell.paused && op.menu.small());
        REQUIRE((op.head.p - cell.world().areas[0].eye).norm() < .0001f);
        auto page = [&](Page p) { return u.press({Action::Page, int(p)}, hand); };
        auto click = [&](Action a, int n = 0) { return u.press({a, n}, hand); };
        REQUIRE(page(Page::Robots));
        REQUIRE(click(Action::Robot, 1));
        REQUIRE(cell.model == 1);
        REQUIRE(click(Action::Arm, 1));
        REQUIRE(cell.arm == 1);
        REQUIRE(page(Page::Control));
        REQUIRE(click(Action::Space, 1));
        REQUIRE(cell.goal().space == Space::Joint);
        REQUIRE(click(Action::Axis, 2));
        REQUIRE(cell.axis == 2);
        auto pos = cell.goal().joints[2];
        REQUIRE(click(Action::Delta, 1));
        REQUIRE(std::abs(cell.goal().joints[2] - pos) > .01f);
        REQUIRE(click(Action::Grip, 1));
        REQUIRE(cell.goal().close == 1);
        REQUIRE(click(Action::Play));
        REQUIRE(!cell.paused);
        REQUIRE(click(Action::Play));
        REQUIRE(cell.paused);
        REQUIRE(page(Page::Simulation));
        auto at = cell.state.step;
        REQUIRE(click(Action::Single));
        REQUIRE(cell.state.step == at + 1);
        REQUIRE(click(Action::Reset));
        REQUIRE(cell.state.step == 0);
        REQUIRE(page(Page::Places));
        REQUIRE(click(Action::Edit));
        REQUIRE(cell.editor.editing && !cell.available());
        REQUIRE(page(Page::Assets));
        REQUIRE(click(Action::Select, 0));
        REQUIRE(cell.editor.selected == 0);
        REQUIRE(!u.op.action({Action::Decoration}, u.t));
        auto initialPose = cell.editor.draft[0];
        REQUIRE(click(Action::Move, 1));
        REQUIRE(click(Action::Rotate, 1));
        REQUIRE(click(Action::Undo));
        REQUIRE(click(Action::Redo));
        REQUIRE(cell.editor.draft[0].yaw > initialPose.yaw);
        REQUIRE(page(Page::Transfer));
        REQUIRE(click(Action::Transfer, 1));
        REQUIRE(cell.editor.draft[0].area == 1 && cell.area == 1);
        REQUIRE(click(Action::Save));
        REQUIRE(!layout.empty() && !cell.editor.editing);
        Layout check;
        REQUIRE(decode(cell.world(), layout, check));
        REQUIRE(check[0].area == 1);
        REQUIRE(click(Action::Edit));
        REQUIRE(click(Action::Restore));
        REQUIRE(click(Action::Cancel));
        REQUIRE(cell.saved()[0].area == 1);
        const int vase = cell.world().find("olive");
        REQUIRE(vase >= 0 && !cell.detached(vase));
        REQUIRE(click(Action::Edit));
        REQUIRE(op.action({Action::Select, vase}, u.t));
        REQUIRE(click(Action::Decoration) && cell.detached(vase));
        REQUIRE(click(Action::Undo) && !cell.detached(vase));
        REQUIRE(click(Action::Redo) && cell.detached(vase));
        REQUIRE(click(Action::Rotate, -1) && cell.detached(vase));
        REQUIRE(page(Page::Transfer));
        REQUIRE(click(Action::Transfer, 0) && cell.detached(vase));
        REQUIRE(click(Action::Save) && cell.detached(vase));
        REQUIRE(decode(cell.world(), layout, check));
        REQUIRE(check[vase].area == 0 && check[vase].detached);
        REQUIRE(click(Action::Edit));
        REQUIRE(op.action({Action::Select, vase}, u.t));
        REQUIRE(click(Action::Decoration) && !cell.detached(vase));
        REQUIRE(click(Action::Cancel) && cell.detached(vase));
        REQUIRE(click(Action::Edit));
        REQUIRE(click(Action::Restore) && !cell.detached(vase));
        REQUIRE(click(Action::Save) && !cell.detached(vase));
        REQUIRE(decode(cell.world(), layout, check) && !check[vase].detached);
        REQUIRE(layout.find("PRL1 ") == 0);
        REQUIRE(click(Action::Place, 0));
        REQUIRE(op.menu.small());
        REQUIRE(click(Action::Hide));
        REQUIRE(op.menu.hidden());
        auto& operatorHand = u.obs.device[hand];
        auto recallPose = sample(operatorHand.hand, hand, .045f, true);
        REQUIRE(sampleHand(operatorHand, recallPose, hand, false));
        REQUIRE(operatorHand.palmUp && !operatorHand.pinch);
        u.wait(35);
        REQUIRE(op.menu.hidden());
        u.wait(32);
        REQUIRE(op.menu.small());
        u.wait(75);
        REQUIRE(op.menu.small());
        REQUIRE(sampleHand(operatorHand, sample(operatorHand.hand, hand, .045f), hand, false));
        u.tick();
        REQUIRE(click(Action::Play));
        REQUIRE(!cell.paused);
        u.aimAt({.39f, .04f, .62f}, hand);
        u.wait();
        u.obs.device[hand].pinch = true;
        u.tick();
        REQUIRE(op.drag == Drag::Tool);
        auto before = cell.goal().p;
        u.obs.device[hand].hand.z += .01f;
        u.tick();
        REQUIRE(cell.goal().p.z > before.z + .008f);
        u.obs.device[1 - hand].fingers = true;
        u.obs.device[1 - hand].hand = u.obs.head.p + Vec{.05f, .34f, -.20f};
        u.tick();
        u.obs.device[1 - hand].pinch = true;
        u.tick();
        REQUIRE(cell.goal().close > .99f);
        u.obs.device[hand].fingers = false;
        u.tick();
        REQUIRE(op.drag == Drag::None && cell.paused);
        u.obs.device[hand].fingers = true;
        u.tick();
        REQUIRE(op.drag == Drag::None);
        u.tick(.012f, false);
        REQUIRE(!op.laser && cell.paused);
    }
    Session u;
    u.obs.valid = u.obs.tracked = true;
    auto& op = u.op;
    auto& c = op.cell;
    REQUIRE(c.begin(u.physics, 0));
    u.wait();
    REQUIRE(c.edit());
    op.menu.show(Page::Edit);
    op.positionPanel();
    auto& tool = u.obs.device[1];
    tool.aimValid = true;
    auto point = [&](Vec target) {
        Vec start = {.08f, -.85f, .54f};
        tool.aim.p = op.origin.point(start);
        Vec d = (target - start).normalized();
        auto a = std::atan2(-d.x, d.y);
        tool.aim.r = op.origin.r * Quat::axis(up, a) * Quat::axis(right, std::asin(d.z));
        u.wait(30);
    };
    point(c.saved()[1].pose.p);
    tool.trigger = 1;
    u.tick();
    REQUIRE(op.drag == Drag::Placement && c.editor.selected == 1);
    auto goal = c.saved()[1].pose.p + right * .047f;
    point(goal);
    tool.trigger = 0;
    u.tick();
    REQUIRE(c.editor.draft[1].pose.p.x > c.saved()[1].pose.p.x + .025f);
    auto old = c.editor.draft[1].pose.p;
    REQUIRE(!c.editor.propose(c.world(), 0, c.saved()[0].pose.p, 0));
    REQUIRE(!c.editor.accept());
    REQUIRE((old - c.editor.draft[1].pose.p).norm() == 0);
    c.write = [](const World&, const std::string&) { return false; };
    REQUIRE(!c.finishEdit(true) && c.editor.editing);
    REQUIRE(c.finishEdit(false));
    REQUIRE(c.run(true));
    point(c.state.objects[1].pose.p);
    tool.trigger = 1;
    u.tick();
    REQUIRE(op.drag == Drag::Item && c.requested.action.item == 1);
    tool.trigger = 0;
    u.tick();
    REQUIRE(c.requested.action.item == -1);
    point({.42f, 0, .55f});
    tool.trigger = 1;
    u.tick();
    REQUIRE(op.drag == Drag::Tool);
    tool.squeeze = .73f;
    u.tick();
    REQUIRE(std::abs(c.goal().close - .73f) < .001f);
    tool.aimValid = false;
    u.tick();
    REQUIRE(c.paused);
    REQUIRE(!op.hands[1].fingers);
    int dial = c.world().find("cabinet_dial");
    REQUIRE(dial >= 0);
    REQUIRE(op.action({Action::Mechanism, dial}, u.t));
    REQUIRE(op.action({Action::Drive, -1}, u.t));
    REQUIRE(c.requested.action.value < -.5f);
    REQUIRE(op.action({Action::Drive, 1}, u.t));
    REQUIRE(c.requested.action.value > .5f);
    REQUIRE(op.action({Action::Drive, 0}, u.t));
    REQUIRE(c.requested.action.value == 0);
    REQUIRE(op.action({Action::Release, 0}, u.t));
    REQUIRE(c.requested.action.item == -1);
    REQUIRE(op.action({Action::Mechanism, c.world().find("island_hinge")}, u.t));
    REQUIRE(!op.action({Action::Drive, -1}, u.t));
    op.menu.show(Page::Dock);
    op.menu.controllers = op.menu.hands = 0;
    for (auto access : {0, 1, 2, 3, 7, -1}) {
        op.menu.handAccess = access;
        REQUIRE(op.menu.acceptsHands() == (access == 0 || access == 1));
    }
    op.menu.handAccess = 3;
    c.english = true;
    c.tell(Note::Ready);
    auto dock = dashboard(c, op.menu);
    REQUIRE(std::any_of(dock.elements.begin(), dock.elements.end(), [](const Label& e) {
        return e.text == "Allow hand tracking in system settings.";
    }));
    std::cout << "Both hands separately, two-hand grip, controller, editor, tracking loss and "
                 "focus passed\n";
}
