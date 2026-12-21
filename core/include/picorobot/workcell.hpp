#pragma once
#include "connection.hpp"
#include "layout.hpp"
#include "posture.hpp"
#include <functional>
#include <utility>

namespace pr {
enum class Note {
    None,
    Ready,
    Bounds,
    Occupied,
    NoSpace,
    Saved,
    Unsaved,
    InvalidLayout,
    Tracking,
    Physics,
    NoPolicy,
    NoObject,
    Disconnected,
    Changed,
    Paused,
    Reset,
    Restored,
    Edit,
    Focus
};
struct Workcell {
    using Read = std::function<std::string(const World&)>;
    using Write = std::function<bool(const World&, const std::string&)>;
    Physics* local = nullptr;
    Read read;
    Write write;
    Connection link;
    std::array<Layout, worldCount> layouts{};
    Editor editor;
    State state{};
    Command requested{};
    Manual direct;
    VerticalLift lift;
    BodyTrim trim;
    const Policy* custom = nullptr;
    BodyInput body{};
    Mode mode = Mode::Direct;
    int model = 0, scene = 0, area = 0, arm = 0, axis = 0;
    bool paused = true, host = false, english = false, fault = false;
    double clock = 0, noticeUntil = 0, remainder = 0;
    int budget = 0;
    uint64_t epoch = 0;
    Note note = Note::None;
    const World& world() const { return worlds[scene]; }
    const Robot& robot() const { return robots[model]; }
    Layout& saved() { return layouts[scene]; }
    Target& goal() { return requested.arms[arm]; }
    const Target& goal() const { return requested.arms[arm]; }
    PolicyInput input() const { return {robot(), world(), state, requested, arm, body}; }
    bool detached(int i) const {
        return (editor.editing ? editor.draft : layouts[scene])[i].detached;
    }
    Pose itemPose(int i) const { return editor.editing ? editor.pose(i) : state.objects[i].pose; }
    void tell(Note n, float seconds = 2.45f) {
        noticeUntil = clock + seconds;
        note = n;
    }
    bool begin(Physics& physics, double now, Read reader = {}, Write writer = {}) {
        local = &physics;
        clock = now;
        read = std::move(reader);
        write = std::move(writer);
        bool valid = true;
        for (int i = 0; i < worldCount; ++i) {
            layouts[i] = initial(worlds[i]);
            if (read) {
                auto data = read(worlds[i]);
                if (!data.empty() && !decode(worlds[i], data, layouts[i]))
                    valid = false;
            }
        }
        area = world().initial;
        if (!reset())
            return false;
        tell(valid ? Note::Ready : Note::InvalidLayout, 4);
        return true;
    }
    bool reset() {
        ++epoch;
        fault = false;
        paused = true;
        remainder = 0;
        budget = 0;
        mode = Mode::Direct;
        trim.clear();
        custom = nullptr;
        link.stop();
        requested = home(robot());
        arm = axis = 0;
        if (!initialise(state, robot(), world(), saved()))
            return fail();
        if (host)
            link.start(robot(), world(), saved(), epoch, clock);
        else {
            if (!local || !local->reset(robot(), world(), saved()))
                return fail();
            state = local->state();
        }
        tell(Note::Reset);
        return true;
    }
    bool fail() {
        fault = true;
        hold();
        tell(Note::Physics);
        return false;
    }
    bool connected() const {
        return !host || (link.phase == Connection::Phase::Connected && link.received > 0);
    }
    bool linkFailed() const {
        return host && (link.phase == Connection::Phase::Lost ||
                        link.phase == Connection::Phase::Mismatch ||
                        link.phase == Connection::Phase::Rejected);
    }
    bool available() const { return !editor.editing && !fault && connected(); }
    bool selectRobot(int i) {
        if (editor.editing || i < 0 || i >= robotCount)
            return false;
        model = i;
        return reset();
    }
    bool selectWorld(int i) {
        if (editor.editing || i < 0 || i >= worldCount)
            return false;
        scene = i;
        area = world().initial;
        return reset();
    }
    bool chooseHost(bool remote) {
        if (editor.editing)
            return false;
        host = remote;
        return reset();
    }
    bool edit() {
        if (editor.editing)
            return false;
        hold();
        if (mode == Mode::Trim)
            manual();
        editor.open(saved());
        tell(Note::Edit);
        return true;
    }
    bool finishEdit(bool save) {
        if (!editor.editing)
            return false;
        if (!save) {
            editor.close();
            tell(Note::Paused);
            return true;
        }
        auto encoded = encode(world(), editor.draft);
        Layout valid;
        if (!decode(world(), encoded, valid)) {
            tell(Note::InvalidLayout);
            return false;
        }
        if (write && !write(world(), encoded)) {
            tell(Note::Unsaved);
            return false;
        }
        saved() = valid;
        editor.close();
        if (!reset())
            return false;
        tell(Note::Saved);
        return true;
    }
    void hold() {
        paused = true;
        budget = 0;
        remainder = 0;
        requested.action = {};
    }
    void stopInput() {
        hold();
        body = BodyInput{};
        if (mode != Mode::Direct || custom)
            manual();
        tell(Note::Tracking);
    }
    void suspend() {
        stopInput();
        if (host)
            link.stop(Connection::Phase::Lost);
    }
    bool run(bool play) {
        if (!play) {
            hold();
            tell(Note::Paused);
            return true;
        }
        if (!available())
            return false;
        if (paused && mode == Mode::Trim && !trim.start(input())) {
            stopInput();
            return false;
        }
        paused = false;
        tell(Note::None);
        return true;
    }
    bool single() {
        if (!available() || !paused)
            return false;
        budget = std::min(budget + 1, wire::maxSteps);
        return true;
    }
    void manual() {
        mode = Mode::Direct;
        trim.clear();
        custom = nullptr;
        for (int a = 0; a < robot().arms; ++a)
            requested.arms[a] = observed(robot(), a, state.arms[a], Space::Joint);
        requested.action = {};
    }
    bool chooseArm(int a) {
        if (a < 0 || a >= robot().arms || editor.editing)
            return false;
        if (mode == Mode::Trim)
            hold();
        if (mode == Mode::Lift || mode == Mode::Trim)
            manual();
        arm = a;
        axis = 0;
        return true;
    }
    bool chooseSpace(Space s) {
        if (editor.editing)
            return false;
        if (mode != Mode::Direct || custom)
            manual();
        auto target = observed(robot(), arm, state.arms[arm], s);
        return set(target);
    }
    bool set(const Target& target) {
        if (editor.editing || fault || mode != Mode::Direct || custom)
            return false;
        Arm test;
        if (!solve(robot(), arm, target, test)) {
            tell(Note::Bounds, 1.2f);
            return false;
        }
        goal() = target;
        return true;
    }
    bool delta(int joint, float amount) {
        if (joint < 0 || joint >= robot().dof(arm))
            return false;
        if (goal().space != Space::Joint && !chooseSpace(Space::Joint))
            return false;
        auto t = goal();
        auto range = robot().limitAt(arm, joint);
        t.joints[joint] = bounded(t.joints[joint] + amount, range.low, range.high);
        return set(t);
    }
    bool nudge(Vec offset, Quat rotation = {}) {
        if (goal().space == Space::Joint && !chooseSpace(Space::Tool))
            return false;
        auto t = goal();
        t.p += offset;
        t.r = rotation * t.r;
        return set(t);
    }
    bool grip(float amount) {
        auto t = goal();
        t.close = unit(amount);
        return set(t);
    }
    bool algorithm(Mode next, const Policy* policy = nullptr) {
        if (!available())
            return false;
        if (next == Mode::Host && (!host || !link.plugin)) {
            tell(Note::NoPolicy);
            return false;
        }
        if (next == Mode::Lift && !lift.ready(input())) {
            tell(Note::NoObject);
            return false;
        }
        if (next == Mode::Trim) {
            hold();
            manual();
            if (!trim.start(input())) {
                tell(Note::Tracking);
                return false;
            }
        } else if (mode == Mode::Trim || next == Mode::Direct)
            manual();
        mode = next;
        custom = policy;
        requested.action = {};
        return true;
    }
    Command sample() const {
        if (mode == Mode::Lift)
            return lift.sample(input());
        if (mode == Mode::Trim)
            return trim.sample(input());
        return (custom ? custom : &direct)->sample(input());
    }
    bool validate(const Command& c) const {
        Arm dest;
        for (int a = 0; a < robot().arms; ++a)
            if (!solve(robot(), a, c.arms[a], dest))
                return false;
        return validAction(world(), c.action);
    }
    void update(double now, float elapsed) {
        clock = now;
        if (now > noticeUntil)
            note = Note::None;
        if (fault)
            return;
        if (mode == Mode::Trim) {
            auto status = trim.prepare(input());
            if (status != BodyTrim::Status::Ready) {
                stopInput();
                if (status == BodyTrim::Status::Limit)
                    tell(Note::Bounds);
            }
        }
        if (!paused && available()) {
            remainder += bounded(elapsed, 0, .05f);
            int steps = int(remainder / double(physicsDt));
            remainder -= steps * double(physicsDt);
            budget = std::min(wire::maxSteps * 2, budget + steps);
        }
        if (host) {
            auto cmd = sample();
            if (!validate(cmd)) {
                stopInput();
                tell(Note::Bounds);
                return;
            }
            if (link.update(now, budget, arm, mode == Mode::Host, cmd, body))
                state = link.last;
            if (linkFailed()) {
                if (!paused || mode != Mode::Direct) {
                    hold();
                    manual();
                    tell(Note::Disconnected);
                }
            }
        } else {
            while (budget > 0) {
                auto cmd = sample();
                if (!validate(cmd)) {
                    hold();
                    manual();
                    tell(Note::Bounds);
                    return;
                }
                if (!local->advance(cmd)) {
                    fail();
                    return;
                }
                state = local->state();
                --budget;
            }
        }
        if (mode == Mode::Lift && lift.finished(state)) {
            hold();
            manual();
            tell(Note::Paused);
        }
    }
};
} // namespace pr
