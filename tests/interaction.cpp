#include <cstdio>
#include <cstdlib>
#include <limits>
#include <picorobot/scene.hpp>
using namespace pr;
#define REQUIRE(x)                                                                                 \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            std::fprintf(stderr, "Check failed %s:%d: %s\n", __FILE__, __LINE__, #x);              \
            std::exit(1);                                                                          \
        }                                                                                          \
    } while (false)

int main() {
    Workcell a;
    double t = 1.;
    auto run = [&](int frames, Input in = Input{}) {
        for (int j = 0; j < frames; ++j) {
            t += .01;
            a.update(t, .01f, in);
        }
    };
    auto click = [&](Action b) { a.act(b, t); };
    run(1225);
    REQUIRE(a.score.success);
    run(140);
    REQUIRE(!a.score.success);
    click(Action::Replay);
    REQUIRE(a.replay && a.link.phase == Connection::Phase::Local);
    click(Action::Forward);
    REQUIRE(a.paused && a.state.step >= 500);
    auto pos = a.state.step;
    run(20);
    REQUIRE(a.state.step == pos);
    click(Action::Backward);
    REQUIRE(a.state.step < pos);
    click(Action::Replay);
    REQUIRE(!a.replay);
    click(Action::Algorithm);
    REQUIRE(a.mode == Mode::Manual);
    run(2, {true, true, {.2f, 0, .2f}, 0, 1});
    REQUIRE(!a.engaged);
    run(1, {true, false, {}, 0, 1});
    run(1, {true, true, {.2f, 0, .2f}, 0, 1});
    REQUIRE(a.engaged);
    const Vec origin = a.target.arms[0].p;
    run(10, {true, true, {.25f, 0, .2f}, 0, 1});
    REQUIRE(std::abs(a.target.arms[0].p.x - origin.x - .045f) < .00001f);
    // Drop tracking before reaching a distant target. The tool may not continue toward it.
    run(1, {true, true, {.39f, 0, .2f}, 0, 1});
    const Vec lost = forwardKinematics(a.robot(), 0, a.state.arms[0]).tcp.p;
    run(40, {});
    REQUIRE(!a.engaged);
    REQUIRE((a.target.arms[0].p - lost).norm() < .0001f);
    REQUIRE((forwardKinematics(a.robot(), 0, a.state.arms[0]).tcp.p - lost).norm() < .0001f);
    run(3, {true, true, {.3f, 0, .2f}, 0, 1});
    REQUIRE(!a.engaged);
    click(Action::Reset);
    // Complete a transfer using the same incremental controls as the headset.
    for (int j = 0; j < 4; ++j) {
        click(Action::Lower);
        run(25);
    }
    click(Action::Grip);
    run(35);
    for (int j = 0; j < 3; ++j) {
        click(Action::Raise);
        run(25);
    }
    run(330);
    REQUIRE(a.held() && a.score.bestHold > 3);
    for (int j = 0; j < 14; ++j) {
        click(Action::Right);
        run(15);
    }
    for (int j = 0; j < 3; ++j) {
        click(Action::Lower);
        run(25);
    }
    click(Action::Grip);
    run(125);
    REQUIRE(a.score.success);
    click(Action::Capture);
    REQUIRE(a.confirmRecord && !a.recording);
    click(Action::Capture);
    REQUIRE(a.recording);
    click(Action::Replay);
    REQUIRE(!a.replay);
    click(Action::Capture);
    REQUIRE(!a.recording);
    click(Action::Guide);
    for (const auto& b : controls(a)) {
        const auto& p = panels[b.panel];
        Vec origin{0, -.93f, .34f};
        Vec aim = p.point((b.x + b.w * .5f) / p.w, (b.y + b.h * .5f) / p.h);
        Cursor c;
        REQUIRE(c.ray(a, origin, (aim - origin).normalized(), true, false, .01f) == b.action);
        REQUIRE(c.ray(a, origin, (aim - origin).normalized(), true, false, .01f) == Action::None);
        c.reset();
        int dwell = 0;
        for (int j = 0; j < 320; ++j)
            if (c.ray(a, origin, (aim - origin).normalized(), false, true, .01f) == b.action)
                ++dwell;
        REQUIRE(dwell == 1);
    }
    for (int i = 0; i < robotCount; ++i) {
        a.robotIndex = i;
        a.reset(t);
        if (a.robot().arms > 1) {
            click(Action::Arm);
            REQUIRE(a.active == 1);
        }
        Scene scene;
        scene.draw(a, {});
        for (auto& part : scene.parts)
            REQUIRE(part.pose.valid() && part.size.x > 0 && part.size.y > 0 && part.size.z > 0);
    }
    Arm unused;
    REQUIRE(!solve(robots[0], 0, {{10, 0, 0}, 1}, unused));
    REQUIRE(!solve(robots[0], 0, {{0, std::numeric_limits<float>::infinity(), .1f}, 1}, unused));
    bool plugin, newton;
    REQUIRE(wire::accept(("PR1 A 4 arc " + std::string(robots[0].fingerprint) + " 1 1").c_str(),
                         robots[0], 4, plugin, newton));
    REQUIRE(plugin && newton);
    REQUIRE(!wire::accept("PR1 A 4 arc x 1 1", robots[0], 4, plugin, newton));
    State state;
    const char* valid = "PR1 S 19 1 5 1 -0.14 -0.08 0.025 0 0 0 1 0 0 0 0 -1 1 0 0 0 0 0 0";
    REQUIRE(wire::snapshot(valid, robots[0], 19, 1, state));
    REQUIRE(state.step == 5);
    REQUIRE(!wire::snapshot(valid, robots[0], 20, 1, state));
    REQUIRE(!wire::snapshot(valid, robots[0], 19, 2, state));
    REQUIRE(!wire::snapshot("PR1 S 19 1 6 1 nan", robots[0], 19, 1, state));
    REQUIRE(!wire::snapshot((std::string(valid) + " 0").c_str(), robots[0], 19, 1, state));
    REQUIRE(!wire::snapshot("PR1 S 19 1 4 1", robots[0], 19, 1, state));
    REQUIRE(state.step == 5);
    std::puts(
        "Manual pick, clutch, release, replay, gaze, layouts, geometry and wire checks passed");
}
