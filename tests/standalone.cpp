#include <chrono>
#include <fstream>
#include <iostream>
#include <picorobot/local.hpp>
#include <sstream>
#define REQUIRE(x)                                                                                 \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            std::cerr << #x << " at line " << __LINE__ << " " << sim.error << "\n";                \
            return 1;                                                                              \
        }                                                                                          \
    } while (false)

int main(int argc, char** argv) {
    if (argc < 2)
        return 2;
    pr::Standalone sim;
    sim.source = [&](const pr::Robot& r, const pr::World& w) {
        std::ifstream f(std::string(argv[1]) + "/" + std::string(r.id) + "_" + std::string(w.id) +
                        ".xml");
        std::ostringstream s;
        s << f.rdbuf();
        return s.str();
    };
    auto& world = pr::worlds[0];
    for (auto& r : pr::robots) {
        auto layout = pr::initial(world);
        auto incompatible = world;
        incompatible.fingerprint = "000000000000000000000000";
        REQUIRE(!sim.reset(r, incompatible, layout));
        REQUIRE(sim.error.find("does not match") != std::string::npos);
        REQUIRE(sim.reset(r, world, layout));
        auto command = pr::home(r);
        auto start = std::chrono::steady_clock::now();
        for (int i = 0; i < 640; ++i)
            REQUIRE(sim.advance(command));
        REQUIRE(sim.state().step == 640);
        std::cout << r.id << " objects=" << world.count << " mean_ms="
                  << std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() -
                                                               start)
                             .count() /
                         640
                  << std::endl;
        for (int i = 0; i < world.count; ++i) {
            auto& item = world.items[i];
            auto& state = sim.state().objects[i];
            REQUIRE(state.pose.valid());
            if ((item.base.p - state.pose.p).norm() > .009f)
                std::cerr << item.id << " drift=" << (item.base.p - state.pose.p).norm()
                          << std::endl;
            REQUIRE((item.base.p - state.pose.p).norm() < .009f);
        }
        int driven = 0;
        for (int i = 0; i < world.count; ++i) {
            auto& item = world.items[i];
            if (!item.driven())
                continue;
            float desired = item.hi * .69f;
            command.action = {i, desired, {}};
            for (int k = 0; k < 690; ++k)
                REQUIRE(sim.advance(command));
            auto got = sim.state().objects[i].value;
            std::cout << "  " << item.id << " value=" << got << " goal=" << desired << std::endl;
            REQUIRE(got > desired * .62f && got <= item.hi + .02f);
            command.action.value = 0;
            for (int k = 0; k < 300; ++k)
                REQUIRE(sim.advance(command));
            REQUIRE(std::abs(sim.state().objects[i].value) < std::max(.003f, .15f * item.hi));
            ++driven;
        }
        REQUIRE(driven > 0);
        command = pr::home(r);
        REQUIRE(sim.reset(r, world, layout));
        auto& t = command.arms[0];
        int tea = world.find("tea");
        for (int i = 0; i < 1950; ++i) {
            t.p.z = .228f - .200f * pr::smooth(i / 760.f) + .143f * pr::smooth((i - 1210) / 610.f);
            t.close = pr::smooth((i - 775) / 335.f);
            REQUIRE(sim.advance(command));
        }
        std::cout << "  lift=" << sim.state().objects[tea].pose.p.z - .025f
                  << " contacts=" << sim.state().arms[0].normal[0] << ","
                  << sim.state().arms[0].normal[1] << std::endl;
        REQUIRE(sim.state().objects[tea].pose.p.z > .15f);
        REQUIRE(sim.state().arms[0].holding());
        t.close = 0;
        for (int i = 0; i < 480; ++i)
            REQUIRE(sim.advance(command));
        REQUIRE(sim.state().objects[tea].pose.p.z < .033);
        auto direct = pr::observed(r, 0, sim.state().arms[0], pr::Space::Joint);
        float q0 = direct.joints[0];
        direct.joints[0] += q0 > 0 ? -.094f : .094f;
        t = direct;
        for (int k = 0; k < 620; ++k)
            REQUIRE(sim.advance(command));
        REQUIRE(std::abs(sim.state().arms[0].q[0] - t.joints[0]) < .01f);
        REQUIRE(sim.reset(r, world, layout));
        REQUIRE(sim.state().step == 0);
    }
    return 0;
}
