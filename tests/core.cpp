#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <picorobot/local.hpp>
#include <picorobot/policy.hpp>
#define CHECK(x)                                                                                   \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            std::fprintf(stderr, "Failed at %s:%d: %s\n", __FILE__, __LINE__, #x);                 \
            std::exit(1);                                                                          \
        }                                                                                          \
    } while (false)

using namespace pr;
int main() {
    for (auto& r : robots) {
        for (bool grasp : {true, false}) {
            Bench simulation;
            CHECK(simulation.reset(r));
            Score metrics;
            for (int k = 0; k < 6500; ++k) {
                auto& state = simulation.state();
                auto target = policy(Mode::Demo).sample(r, state, {}, 0);
                if (!grasp)
                    target.arms[0].close = 0;
                CHECK(simulation.advance(target));
                for (int i = 0; i < r.arms; ++i) {
                    auto actual = forwardKinematics(r, i, state.arms[i]).tcp;
                    CHECK((actual.p - target.arms[i].p).norm() < 1e-4f);
                    CHECK(std::abs(actual.r.w - 1) < 1e-5f);
                }
                metrics.observe(state, physicsDt);
            }
            std::printf("%s close=%d lift=%.5f hold=%.3f settle=%.3f x=%.4f\n", r.id.data(), grasp,
                        metrics.lift, metrics.bestHold, metrics.settle,
                        simulation.state().cube.p.x);
            CHECK(metrics.success == grasp);
            if (!grasp)
                CHECK(metrics.lift < 1e-5f);
        }
    }
}
