#include <chrono>
#include <cstdio>
#include <picorobot/connection.hpp>
#include <thread>
using namespace pr;
static double clockNow() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch())
        .count();
}
int main(int argc, char** argv) {
    for (int n = 0; n < robotCount; ++n) {
        auto& r = robots[n];
        if (argc > 1 && argv[1] != r.id)
            continue;
        Connection link;
        auto t = clockNow();
        link.start(r, uint64_t(t * 1e6), t);
        Score score;
        uint64_t steps = 0;
        double worst = 0;
        while (clockNow() - t < 135) {
            if (link.update(clockNow(), Mode::Demo, 0, true, false, home(r))) {
                score.observe(link.last, (link.last.step - steps) * physicsDt);
                steps = link.last.step;
                worst = std::max(worst, link.rtt);
                if (steps >= 6200)
                    break;
            }
            if (link.phase >= Connection::Phase::Lost)
                break;
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
        }
        std::printf("%s phase=%d snapshots=%llu steps=%llu max_rtt_ms=%.1f lift=%.3f hold=%.3f "
                    "settled=%.3f\n",
                    r.id.data(), int(link.phase), (unsigned long long)link.received,
                    (unsigned long long)steps, worst * 1000, score.lift, score.bestHold,
                    score.settle);
        if (!score.success || !link.newton || link.received < 200 || steps < 6200)
            return 1;
        link.update(clockNow() + 1.05, Mode::Demo, 0, true, false, home(r));
        if (link.phase != Connection::Phase::Lost)
            return 2;
    }
}
