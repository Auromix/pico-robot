#include <fstream>
#include <iostream>
#include <limits>
#include <picorobot/contact.hpp>
#include <picorobot/environment.hpp>
#include <picorobot/light.hpp>
#include <picorobot/mesh.hpp>
#include <picorobot/workcell.hpp>
#include <sstream>

#define REQUIRE(x)                                                                                 \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            std::cerr << __LINE__ << ": " << #x << '\n';                                           \
            return 1;                                                                              \
        }                                                                                          \
    } while (false)
using namespace pr;
std::vector<uint8_t> bytes(const std::string& file) {
    std::ifstream stream(file, std::ios::binary);
    return {(std::istreambuf_iterator<char>(stream)), {}};
}

int main() {
    REQUIRE(robotCount >= 3 && worldCount >= 1);
    {
        StepWindow window;
        REQUIRE(window.next(-1) == 0 && window.next(1) == 1 && window.next(25) == 12);
        window.acknowledge(0, .18, true);
        REQUIRE(window.limit == 12);
        window.acknowledge(12, .083, true);
        REQUIRE(window.next(50) == 6);
        for (int i = 0; i < 40; ++i)
            window.acknowledge(4, .09, false);
        REQUIRE(window.next(25) == 4);
        for (int i = 0; i < 5; ++i)
            window.acknowledge(4, .018, false);
        REQUIRE(window.limit == 5);
        for (int i = 0; i < 200; ++i)
            window.acknowledge(window.limit, .014, false);
        REQUIRE(window.next(999) == wire::maxSteps);
        // Two long frames force a cut. Replies observed on the next 40 ms
        // poll should recover without confusing them with a series of misses.
        window.acknowledge(25, .090, true);
        window.acknowledge(12, .090, true);
        REQUIRE(window.limit == 6);
        for (int i = 0; i < 120; ++i)
            window.acknowledge(window.limit, .04, false);
        REQUIRE(window.limit == 6);
        for (int i = 0; i < 70; ++i)
            window.acknowledge(window.limit, .04, true);
        REQUIRE(window.limit == 20);
        window.acknowledge(20, .06, true);
        REQUIRE(window.limit == 20);
        window.acknowledge(20, .06, false);
        REQUIRE(window.limit == 10);
        for (int i = 0; i < 100; ++i) {
            window.acknowledge(0, .04, true);
            window.acknowledge(3, .04, true);
        }
        REQUIRE(window.limit == 10);
        Connection link;
        link.window = window;
        link.stop(Connection::Phase::Lost);
        REQUIRE(link.window.limit == 12 && link.window.fast == 0 && wire::lease == .25);
    }
    {
        const auto& w = worlds[0];
        int book = w.find("journal");
        REQUIRE(book >= 0);
        const auto& o = w.items[book];
        Pose p = o.base;
        auto flat = contactShadow(w, o, p);
        REQUIRE(flat.opacity > .55f && flat.box > .90f && flat.u.norm() < flat.v.norm());
        REQUIRE(flat.resting > .999f);
        auto separation = [&](Pose pose, Vec vertex) {
            auto plane = supportPlane(w, o, pose);
            return vertex.dot(Vec{plane[0], plane[1], plane[2]}) + plane[3];
        };
        Vec underside = -up * (.5f * o.size.z);
        REQUIRE(std::abs(separation(p, underside)) < .02f);
        REQUIRE(separation(p, -underside) > 0);
        REQUIRE(supportGradient(flat, {}).norm() == 0);
        LightVolume::Sample light{};
        light[1] = .21f;
        light[5] = .41f;
        auto gradient = supportGradient(flat, light);
        REQUIRE(gradient.norm() <= .941f && gradient.norm() > .9f);
        REQUIRE((flat.u.normalized() * gradient.x + flat.v.normalized() * gradient.y - right * .94f)
                    .norm() < .0001f);
        auto tipped = p;
        tipped.r = tipped.r * Quat::axis(right, .45f);
        auto tippedPatch = contactShadow(w, o, tipped);
        REQUIRE(tippedPatch.resting == 0);
        REQUIRE(supportGradient(tippedPatch, light).norm() == 0);
        auto pointOnSupport = tipped.inverse().point(tippedPatch.center - up * supportBias);
        REQUIRE(std::abs(separation(tipped, pointOnSupport)) < .0001f);
        p.r = Quat::axis(up, .5f * pi) * p.r;
        auto turned = contactShadow(w, o, p);
        REQUIRE(std::abs(flat.u.dot(turned.u)) < .0001f);
        REQUIRE((turned.corner(.5f, .5f) - flat.center).norm() < .0002f);
        p.p.z += .12f;
        auto lifted = contactShadow(w, o, p);
        REQUIRE(lifted.u.norm() > flat.u.norm() && lifted.opacity < flat.opacity * .57f);
        REQUIRE(lifted.soft > flat.soft && lifted.resting == 0);
        REQUIRE(separation(p, underside) >= 1);
        for (int j = 0; j < w.count; j++) {
            const auto& body = w.items[j];
            const auto plane = supportPlane(w, body, body.base);
            if (!body.movable())
                REQUIRE(plane == noSupport);
            else {
                REQUIRE(plane != noSupport);
                REQUIRE(std::abs(plane[3] - .5f * body.size.z * plane[2]) < .055f);
            }
        }
    }
    for (const Robot& r : robots) {
        auto data = bytes("assets/robots/" + std::string(r.id) + ".prmesh");
        Visual visual;
        REQUIRE(visual.read(r, data.data(), data.size()));
        REQUIRE(visual.indices.size() > 900);
        REQUIRE(!visual.read(r, data.data(), data.size() - 1));
        data[0] = 0;
        REQUIRE(!visual.read(r, data.data(), data.size()));
        State state;
        REQUIRE(initialise(state, r, worlds[0], initial(worlds[0])));
        std::vector<Pose> poses;
        nodeTransforms(r, state, poses);
        REQUIRE(int(poses.size()) == r.rig->count);
        for (auto p : poses)
            REQUIRE(p.valid());
        for (auto& section : visual.sections)
            REQUIRE(section.link < poses.size());
        for (int a = 0; a < r.arms; ++a) {
            auto tcp = forwardKinematics(r, a, state.arms[a]).tcp;
            REQUIRE((tcp.p - r.home[a]).norm() < .0005f);
            REQUIRE(tcp.r.xyz().norm() < .001f);
            auto q = observed(r, a, state.arms[a], Space::Joint);
            Arm output;
            REQUIRE(solve(r, a, q, output));
            auto limit = r.limitAt(a, 0);
            q.joints[0] = limit.high + .01f;
            REQUIRE(!solve(r, a, q, output));
            q.joints[0] = std::numeric_limits<float>::quiet_NaN();
            REQUIRE(!solve(r, a, q, output));
            auto t = home(r).arms[a];
            t.r = Quat::axis(up, .047f);
            REQUIRE(solve(r, a, t, output));
            auto reached = forwardKinematics(r, a, output).tcp;
            REQUIRE((reached.p - t.p).norm() < .0004f);
            REQUIRE((reached.r * t.r.inverse()).xyz().norm() < .001f);
            t.p.x = 20;
            REQUIRE(!solve(r, a, t, output));
            t = home(r).arms[a];
            t.r.w = 0;
            REQUIRE(!solve(r, a, t, output));
            t = home(r).arms[a];
            t.close = 1.1f;
            REQUIRE(!solve(r, a, t, output));
        }
        VerticalLift sample;
        BodyInput body;
        auto request = home(r);
        auto& scene = worlds[0];
        PolicyInput input = {r, scene, state, request, 0, body};
        REQUIRE(sample.ready(input));
        for (int i = 0; i < 4520; i += 13) {
            state.step = uint64_t(i);
            auto cmd = sample.sample(input);
            Arm dest;
            REQUIRE(solve(r, 0, cmd.arms[0], dest));
        }
        REQUIRE(sample.finished(state));
    }
    for (auto& scene : worlds) {
        LightVolume light;
        auto field = bytes("scenes/" + std::string(scene.id) + "/field.prlight");
        if (!field.empty()) {
            REQUIRE(light.read(scene, field.data(), field.size()));
            REQUIRE(!light.read(scene, field.data(), field.size() - 1));
            auto base = light.sample(light.grid.origin);
            for (int i = 0; i < 15; i++)
                REQUIRE(std::abs(base[i + i / 3] - light.cells[0][i] / 4096.f) < .00001f);
            auto top = light.sample({1000, 1000, 1000});
            REQUIRE(top[0] == light.cells.back()[0] / 4096.f);
            auto mid = light.sample(light.grid.origin + Vec{.5f * light.grid.step.x, 0, 0});
            REQUIRE(std::abs(mid[0] - (light.cells[0][0] + light.cells[1][0]) / 8192.f) < .0001f);
            field[4] ^= 1;
            REQUIRE(!light.read(scene, field.data(), field.size()));
        }
        Environment environment;
        auto mesh = bytes("scenes/" + std::string(scene.id) + "/model.prscene");
        REQUIRE(environment.read(scene, mesh.data(), mesh.size()));
        REQUIRE(environment.triangles > 0);
        auto length = mesh.size();
        REQUIRE(!environment.read(scene, mesh.data(), length - 1));
        mesh.back() = 255;
        REQUIRE(!environment.read(scene, mesh.data(), length));
        mesh[4] ^= 1;
        REQUIRE(!environment.read(scene, mesh.data(), length));
        REQUIRE(!environment.read(scene, nullptr, 0));
        auto layout = initial(scene);
        for (int i = 0; i < scene.count; ++i)
            if (scene.items[i].movable()) {
                REQUIRE(fits(scene, layout, i, layout[i]));
                auto p = layout[i];
                p.pose.p.z += .15f;
                REQUIRE(!fits(scene, layout, i, p));
            }
        for (int i = 0; i < scene.count; ++i) {
            const auto& item = scene.items[i];
            if (!item.decoration.exists())
                continue;
            REQUIRE(item.movable());
            uint32_t removed = 0, retained = 0;
            for (const auto& batch : environment.batches)
                if (batch.item == i) {
                    uint32_t& total = item.decoration.match(batch.texture) ? removed : retained;
                    total += uint32_t(batch.indices.size() / 3);
                }
            REQUIRE(removed && retained);
            if (item.asset == "household/vessel")
                REQUIRE(removed == 5728 && retained == 14080);
            auto noStems = layout;
            noStems[i].detached = true;
            REQUIRE(wire::bindLine(robots[0], scene, 5, noStems) ==
                    wire::bindLine(robots[0], scene, 5, layout));
            auto saved = encode(scene, noStems);
            REQUIRE(saved.find("PRL2 ") == 0);
            Layout parsed;
            REQUIRE(decode(scene, saved, parsed) && parsed[i].detached);
            REQUIRE(encode(scene, parsed) == saved);
            REQUIRE(!decode(scene, saved.substr(0, saved.size() - 2), parsed) &&
                    parsed[i].detached);
            for (int j = 0; j < scene.count; ++j)
                if (scene.items[j].movable() && !scene.items[j].decoration.exists()) {
                    noStems[j].detached = true;
                    REQUIRE(!decode(scene, encode(scene, noStems), parsed) && !parsed[j].detached);
                    break;
                }
        }
        auto raw = encode(scene, layout);
        REQUIRE(raw.find("PRL1 ") == 0);
        Layout out;
        REQUIRE(decode(scene, raw, out));
        auto older = raw;
        older[5] = older[5] == 'a' ? 'b' : 'a';
        REQUIRE(!decode(scene, older, out));
        REQUIRE(encode(scene, out) == raw);
        REQUIRE(!decode(scene, raw + " unexpected", out));
        REQUIRE(!decode(scene, raw.substr(1), out));
        REQUIRE(!decode(scene, raw + " NaN", out));
        auto& robot = robots[0];
        bool plugin = false, newton = false;
        auto ack = "PR3 A 5 " + std::string(robot.fingerprint) + " " +
                   std::string(scene.fingerprint) + " 1 1";
        REQUIRE(wire::accept(ack.c_str(), robot, scene, 5, plugin, newton) && plugin && newton);
        REQUIRE(!wire::accept(ack.c_str(), robot, scene, 6, plugin, newton));
        State snapshot;
        snapshot.step = 4;
        REQUIRE(!wire::snapshot("PR3 S 5 1 0 nan", robot, scene, 5, 1, 0, snapshot) &&
                snapshot.step == 4);
        REQUIRE(!wire::snapshot("PR3 S 5 3 0 0", robot, scene, 5, 1, 0, snapshot));
        REQUIRE(validAction(scene, {}));
        REQUIRE(!validAction(scene, {scene.count, 0, {}}));
        REQUIRE(!validAction(scene, {-2, 0, {}}));
        REQUIRE(Ray{}.obstruction(scene, .1f) <= .1f);
    }
    std::cout << "Pack bindings, mesh bounds, FK, 6D IK and input validation passed\n";
}
