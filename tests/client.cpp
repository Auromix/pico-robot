// Native client against a real host. Uses the identical transport and control
// loop as the on-headset app, across layout changes, policy and joint goals.
#include <chrono>
#include <iostream>
#include <picorobot/workcell.hpp>
#include <thread>
using namespace pr;
#define REQUIRE(x)                                                                                 \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            std::cerr << __LINE__ << ": " << #x << " phase=" << int(cell.link.phase)               \
                      << " steps=" << cell.state.step << "\n";                                     \
            return 1;                                                                              \
        }                                                                                          \
    } while (false)
int main(int argc, char**) {
    bool requirePolicy = argc > 1;
    Workcell cell;
    const auto start = std::chrono::steady_clock::now();
    auto seconds = [&]() {
        return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    };
    auto wait = [&](auto condition, float dt = 0.f) {
        double before = seconds();
        while (!condition() && seconds() - before < 135.) {
            cell.update(seconds(), dt);
            if (cell.fault || cell.link.phase >= Connection::Phase::Lost)
                return false;
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
        }
        return condition();
    };
    cell.host = true;
    for (int w = 0; w < worldCount; ++w) {
        cell.scene = w;
        cell.saved() = initial(cell.world());
        for (int r = 0; r < robotCount; ++r) {
            cell.clock = seconds();
            REQUIRE(cell.selectRobot(r));
            REQUIRE(wait([&] { return cell.connected(); }));
            REQUIRE(cell.link.newton && (!requirePolicy || cell.link.plugin));
            REQUIRE(cell.paused && cell.state.step == 0);
            REQUIRE(cell.single());
            REQUIRE(wait([&] { return cell.state.step == 1; }));
            auto cycles = cell.link.received;
            REQUIRE(wait([&] { return cell.link.received > cycles + 2; }));
            REQUIRE(cell.state.step == 1);
            auto arm = cell.robot().arms - 1;
            REQUIRE(cell.chooseArm(arm));
            REQUIRE(cell.chooseSpace(Space::Joint));
            auto startQ = cell.state.arms[arm].q[0];
            REQUIRE(cell.delta(0, startQ > 0 ? -.055f : .055f));
            float expected = cell.goal().joints[0];
            REQUIRE(cell.run(true));
            REQUIRE(wait([&] { return cell.state.step > 580; }, .01f));
            REQUIRE(std::abs(cell.state.arms[arm].q[0] - expected) < .012f);
            if (cell.link.plugin) {
                cell.body.mask = 7;
                cell.body.poses[0].p = {.2f, 0, .32f};
                REQUIRE(cell.algorithm(Mode::Host));
                REQUIRE(wait([&] { return cell.state.step > 980; }, .01f));
                REQUIRE(std::abs(cell.state.arms[arm].q[0] - startQ) > .01f);
                cell.hold();
                REQUIRE(cell.algorithm(Mode::Direct));
            }
            if (cell.world().id != "cloud_home")
                continue;
            REQUIRE(cell.edit());
            int index = cell.world().find("tea");
            REQUIRE(cell.editor.pick(cell.world(), index));
            REQUIRE(cell.editor.nudge(cell.world(), {.03f, .01f, 0}, pi * .5f));
            REQUIRE(cell.finishEdit(true));
            REQUIRE(wait([&] { return cell.connected(); }));
            REQUIRE(cell.state.step == 0);
            auto position = cell.saved()[index].pose.p;
            REQUIRE((cell.state.objects[index].pose.p - position).norm() < .0003f);
            auto hinge = cell.world().find("island_hinge");
            REQUIRE(hinge >= 0);
            cell.requested.action = {hinge, .74f, {}};
            REQUIRE(cell.run(true));
            REQUIRE(wait([&] { return cell.state.step >= 525; }, .01f));
            REQUIRE(cell.state.objects[hinge].value > .5f);
            cell.hold();
            cell.saved() = initial(cell.world());
            REQUIRE(cell.reset());
            REQUIRE(wait([&] { return cell.connected(); }));
            REQUIRE(cell.algorithm(Mode::Lift) && cell.run(true));
            float high = 0;
            REQUIRE(wait(
                [&] {
                    high = std::max(high, cell.state.objects[index].pose.p.z);
                    return cell.paused;
                },
                .008f));
            REQUIRE(high > .145f && cell.state.objects[index].pose.p.z < .034f);
            std::cout << cell.robot().id << " Newton OK lift_mm=" << (high - .025f) * 1000
                      << " messages=" << cell.link.received << " plugin=" << cell.link.plugin
                      << std::endl;
        }
    }
    cell.suspend();
    REQUIRE(!cell.connected() && cell.paused);
}
