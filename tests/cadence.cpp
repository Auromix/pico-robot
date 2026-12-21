// Optional live test. Two deliberate 90 ms frames followed by a fixed poll period.
// Uses the real nonblocking client and a warm Newton service on localhost.
#include <charconv>
#include <chrono>
#include <iostream>
#include <picorobot/workcell.hpp>
#include <thread>

using namespace pr;
using Clock = std::chrono::steady_clock;

static bool lift(int model, int period) {
    Workcell cell;
    while (cell.scene < worldCount && worlds[cell.scene].id != "cloud_home")
        ++cell.scene;
    if (cell.scene >= worldCount)
        return false;
    cell.saved() = initial(cell.world());
    cell.host = true;
    auto start = Clock::now();
    auto time = [&] { return std::chrono::duration<double>(Clock::now() - start).count(); };
    if (!cell.selectRobot(model))
        return false;
    while (!cell.connected()) {
        if (cell.linkFailed() || time() > 120)
            return false;
        cell.update(time(), 0);
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    if (!cell.link.newton || !cell.algorithm(Mode::Lift) || !cell.run(true))
        return false;
    const int object = cell.lift.item;
    const float bottom = cell.state.objects[object].pose.p.z;
    auto height = [&] { return cell.state.objects[object].pose.p.z - bottom; };
    float peak = 0;
    int frames = 0;
    double last = time(), begin = last, maxAge = 0;
    while (!cell.paused && time() - begin < 145) {
        int ms = (frames == 5 || frames == 6) ? 90 : period;
        std::this_thread::sleep_for(std::chrono::milliseconds(ms));
        const double now = time();
        cell.update(now, float(now - last));
        last = now;
        if (cell.fault || cell.linkFailed()) {
            std::cerr << cell.robot().id << " paused at " << cell.state.step
                      << ", age_ms=" << cell.link.expiredAfter * 1000 << '\n';
            return false;
        }
        maxAge = std::max(maxAge, cell.link.rtt);
        peak = std::max(peak, height());
        ++frames;
    }
    std::cout << cell.robot().id << " poll_ms=" << period << " frames=" << frames
              << " elapsed_s=" << last - begin << " sim_s=" << cell.state.time()
              << " max_age_ms=" << maxAge * 1000 << " final_limit=" << cell.link.window.limit
              << " peak_mm=" << peak * 1000 << " end_mm=" << height() * 1000 << std::endl;
    return cell.paused && cell.state.time() >= VerticalLift::duration && peak > .12f &&
           std::abs(height()) < .004f && maxAge <= wire::lease;
}

int main(int argc, char** argv) {
    int period = 40;
    if (argc == 2) {
        std::string_view value(argv[1]);
        auto end = value.data() + value.size();
        auto r = std::from_chars(value.data(), end, period);
        if (r.ec != std::errc{} || r.ptr != end || period < 5 || period > 65) {
            std::cerr << "Expected a poll period from 5 to 65 ms\n";
            return 2;
        }
    } else if (argc > 2)
        return 2;
    for (int i = 0; i < robotCount; ++i)
        if (!lift(i, period))
            return 1;
    return 0;
}
