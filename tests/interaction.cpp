#include <fstream>
#include <iostream>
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
        hand.fingers = true;
        hand.pinch = down;
        Vec shoulder =
            obs.head.p +
            Quat::axis(up, heading(obs.head.r)).rotate({side ? .157f : -.157f, -.042f, -.164f});
        hand.hand = shoulder + (op.origin.point(world) - shoulder).normalized() * .266f;
        hand.palm = {hand.hand, {}};
        hand.palmValid = true;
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
            obs.device[side].pinch = true;
            auto got = tick();
            obs.device[side].pinch = false;
            tick();
            return got == key;
        }
        return false;
    }
};

int main() {
    for (int hand = 0; hand < 2; ++hand) {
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
        REQUIRE(click(Action::Place, 0));
        REQUIRE(op.menu.small());
        REQUIRE(click(Action::Hide));
        u.obs.device[hand].palmUp = true;
        u.wait(67);
        REQUIRE(op.menu.small());
        u.wait(75);
        REQUIRE(op.menu.small());
        u.obs.device[hand].palmUp = false;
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
