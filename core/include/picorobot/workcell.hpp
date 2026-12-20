#pragma once
#include "connection.hpp"
#include "local.hpp"
#include <deque>

namespace pr {
struct Input {
    bool tracked = false, clutch = false;
    Vec hand{};
    float trigger{};
    int source = -1;
};
enum class Action {
    None,
    Robot,
    Algorithm,
    Arm,
    Backend,
    Pause,
    Reset,
    Guide,
    Capture,
    Replay,
    Language,
    Backward,
    Forward,
    Left,
    Right,
    Away,
    Near,
    Raise,
    Lower,
    Grip,
    Center,
    Reconnect
};
struct Frame {
    State s;
    Score score;
    Command target;
    int active{};
    Mode mode{};
};
class Workcell {
    Bench offline;
    Physics& physics;
    double accumulator{};
    Vec grabOrigin{}, toolOrigin{};
    bool awaitingRelease = true;
    int driver = -1;
    bool uiMotion = false;
    std::deque<Frame> history;
    std::deque<Frame> finished;
    size_t index = 0;
    float playback = 0;
    void show(size_t n) {
        index = std::min(n, history.size() - 1);
        const Frame& f = history[index];
        state = f.s;
        score = f.score;
        target = f.target;
        active = f.active;
    }
    void stepPlayback(float dt) {
        if (paused || history.empty())
            return;
        playback += dt;
        while (index + 1 < history.size()) {
            float delta = (history[index + 1].s.step - state.step) * physicsDt;
            if (delta > playback)
                break;
            playback -= delta;
            show(index + 1);
        }
        if (index + 1 >= history.size())
            paused = true;
    }
    void archive() {
        if (history.empty() || state.step != history.back().s.step)
            history.push_back({state, score, target, active, mode});
        while (history.size() > 7200 ||
               (!history.empty() && state.step > history.front().s.step + 45000))
            history.pop_front();
    }
    void freezeTool() {
        if (!engaged && !uiMotion)
            return;
        if (mode != Mode::Manual && mode != Mode::Assist)
            return;
        auto& t = target.arms[active];
        auto p = forwardKinematics(robot(), active, state.arms[active]).tcp.p;
        Arm check;
        if (inVolume(p) && solve(robot(), active, {p, t.close}, check))
            t.p = p;
        raw.arms[active] = t;
    }
    void cancelGrip() {
        engaged = false;
        driver = -1;
        awaitingRelease = true;
        uiMotion = false;
    }
    void setTarget(Target t) {
        Arm a;
        if (!inVolume(t.p) || !solve(robot(), active, t, a)) {
            limited = true;
            return;
        }
        if (robot().arms == 2 && (t.p - raw.arms[1 - active].p).norm() < .143f) {
            limited = true;
            return;
        }
        raw.arms[active] = t;
        limited = false;
    }
    void manual(const Input& input) {
        if (mode != Mode::Manual && mode != Mode::Assist)
            return;
        if (!input.tracked || !input.hand.valid() || !std::isfinite(input.trigger)) {
            if (engaged) {
                freezeTool();
                cancelGrip();
            }
        } else if (!input.clutch) {
            if (engaged) {
                freezeTool();
                cancelGrip();
            }
            awaitingRelease = false;
        } else if (!awaitingRelease) {
            if (!engaged) {
                grabOrigin = input.hand;
                toolOrigin = forwardKinematics(robot(), active, state.arms[active]).tcp.p;
                engaged = true;
                driver = input.source;
                uiMotion = false;
            }
            if (driver != input.source) {
                freezeTool();
                cancelGrip();
                return;
            }
            setTarget({toolOrigin + (input.hand - grabOrigin) * .9f, unit(input.trigger)});
        }
        if (engaged || uiMotion) {
            Command candidate = policy(mode).sample(robot(), state, raw, active);
            Arm a;
            if (solve(robot(), active, candidate.arms[active], a) &&
                inVolume(candidate.arms[active].p))
                target = candidate;
            else
                limited = true;
        }
    }

  public:
    int robotIndex = 0, active = 0;
    Mode mode = Mode::Demo;
    bool host = false, paused = false, replay = false, recording = false, guide = false,
         english = false;
    bool engaged = false, limited = false, fault = false, confirmRecord = false;
    Connection link;
    Command raw{}, target{};
    State state{};
    Score score{};
    uint64_t epoch = 0;
    explicit Workcell(Physics* custom = nullptr) : physics(custom ? *custom : offline) { reset(0); }
    Workcell(const Workcell&) = delete;
    Workcell& operator=(const Workcell&) = delete;
    const Robot& robot() const { return robots[robotIndex]; }
    bool held() const { return state.arms[active].holding(); }
    bool ready() const {
        return replay || !host || (link.phase == Connection::Phase::Connected && link.received > 0);
    }
    bool stopped() const { return fault || (host && link.phase >= Connection::Phase::Lost); }
    float progress() const {
        if (replay && !history.empty()) {
            auto a = history.front().s.step, b = history.back().s.step;
            return a == b ? 0 : unit(float(state.step - a) / float(b - a));
        }
        return mode == Mode::Demo ? unit(state.time() / demoDuration) : unit(score.bestHold / 3.f);
    }
    bool canReplay() const { return history.size() > 1 || finished.size() > 1; }
    void reset(double now, bool loop = false) {
        cancelGrip();
        if (loop) {
            finished = std::move(history);
        } else {
            finished.clear();
        }
        history.clear();
        link.stop();
        accumulator = 0;
        paused = replay = limited = fault = confirmRecord = false;
        active = 0;
        score = {};
        epoch = std::max(epoch + 1, uint64_t(std::max(0., now) * 1e6));
        target = raw = home(robot());
        fault = !physics.reset(robot());
        state = physics.state();
        if (host && !fault)
            link.start(robot(), epoch, now);
        archive();
    }
    void suspend() {
        freezeTool();
        cancelGrip();
        confirmRecord = false;
        if (host && !replay)
            link.stop(Connection::Phase::Lost);
        if (mode != Mode::Demo)
            paused = true;
    }
    void act(Action a, double now) {
        if (a != Action::Capture)
            confirmRecord = false;
        if (a == Action::None)
            return;
        if (a == Action::Language) {
            english = !english;
            return;
        }
        if (a == Action::Guide) {
            guide = !guide;
            return;
        }
        if (a == Action::Center) {
            freezeTool();
            cancelGrip();
            return;
        }
        if (a == Action::Pause) {
            if (stopped() && !replay) {
                reset(now);
                return;
            }
            if (replay && index + 1 == history.size())
                show(0);
            paused = !paused;
            freezeTool();
            cancelGrip();
            return;
        }
        if (a == Action::Reset || a == Action::Reconnect) {
            reset(now);
            return;
        }
        if (a == Action::Replay) {
            if (replay) {
                reset(now);
                return;
            }
            if (!canReplay() || recording)
                return;
            if (finished.size() > history.size() && !score.success)
                history.swap(finished);
            finished.clear();
            link.stop();
            cancelGrip();
            replay = true;
            paused = false;
            playback = 0;
            show(0);
            return;
        }
        if (replay) {
            if (a == Action::Backward || a == Action::Forward) {
                paused = true;
                playback = 0;
                int64_t desired = int64_t(state.step) + (a == Action::Forward ? 500 : -500);
                while (index > 0 && int64_t(history[index].s.step) > desired)
                    --index;
                while (index + 1 < history.size() && int64_t(history[index].s.step) < desired)
                    ++index;
                show(index);
            }
            return;
        }
        if (a == Action::Capture) {
            if (!recording && !confirmRecord) {
                confirmRecord = true;
                return;
            }
            recording = !recording;
            confirmRecord = false;
            return;
        }
        if (a == Action::Robot) {
            robotIndex = (robotIndex + 1) % robotCount;
            reset(now);
            return;
        }
        if (a == Action::Backend) {
            host = !host;
            if (mode == Mode::Host)
                mode = Mode::Demo;
            reset(now);
            return;
        }
        if (a == Action::Algorithm) {
            mode = Mode((int(mode) + 1) % (host && link.plugin ? 4 : 3));
            reset(now);
            return;
        }
        if (a == Action::Arm) {
            if (robot().arms > 1 && mode != Mode::Demo) {
                freezeTool();
                cancelGrip();
                active = 1 - active;
            } else if (mode == Mode::Demo) {
                mode = Mode::Manual;
                reset(now);
            } else
                guide = !guide;
            return;
        }
        if ((mode != Mode::Manual && mode != Mode::Assist) || paused || !ready())
            return;
        auto requested = raw.arms[active];
        switch (a) {
        case Action::Left:
            requested.p.x -= .02f;
            break;
        case Action::Right:
            requested.p.x += .02f;
            break;
        case Action::Away:
            requested.p.y += .02f;
            break;
        case Action::Near:
            requested.p.y -= .02f;
            break;
        case Action::Raise:
            requested.p.z = std::min(.28f, requested.p.z + .05f);
            break;
        case Action::Lower:
            requested.p.z = std::max(.028f, requested.p.z - .05f);
            break;
        case Action::Grip:
            requested.close = requested.close > .5f ? 0 : 1;
            break;
        default:
            return;
        }
        cancelGrip();
        uiMotion = true;
        setTarget(requested);
    }

    void update(double now, float dt, Input input = {}) {
        dt = bounded(dt, 0, .05f);
        if (replay) {
            stepPlayback(dt);
            return;
        }
        if (stopped())
            return;
        if (mode == Mode::Demo && !paused && state.time() >= demoDuration) {
            reset(now, true);
            return;
        }
        if (!paused && ready())
            manual(input);
        if (host) {
            if (link.update(now, mode, active, !paused, engaged || uiMotion, target)) {
                auto prev = state.step;
                state = link.last;
                score.observe(state, float(state.step - prev) * physicsDt);
                if (mode == Mode::Demo)
                    target = policy(mode).sample(robot(), state, raw, active);
                archive();
            }
            if (stopped())
                cancelGrip();
            return;
        }
        if (paused)
            return;
        accumulator += dt;
        while (accumulator + 1.e-9 >= physicsDt) {
            if (mode == Mode::Demo)
                target = policy(mode).sample(robot(), state, raw, active);
            if (!physics.advance(target)) {
                fault = true;
                cancelGrip();
                return;
            }
            state = physics.state();
            score.observe(state, physicsDt);
            accumulator -= physicsDt;
        }
        archive();
    }
};
} // namespace pr
