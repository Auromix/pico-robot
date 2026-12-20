#pragma once
#include "tracking.hpp"
#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <ctime>
#include <deque>
#include <iomanip>
#include <locale>
#include <mutex>
#include <sstream>
#include <thread>

namespace headset {
// Opt-in local JSONL. The queue cannot hold up the user's XR render thread while
// Android flushes storage. A skipped frame is visible in the counter and frame IDs.
class Capture {
    std::mutex guard;
    std::condition_variable wake;
    std::deque<std::string> queue;
    std::thread writer;
    bool ending = false;
    std::atomic<bool> failed{false};
    unsigned dropped = 0;
    uint64_t recordingEpoch{};
    static void vec(std::ostream& f, XrVector3f p) {
        f << '[' << p.x << ',' << p.y << ',' << p.z << ']';
    }
    static void pose(std::ostream& f, XrPosef p) {
        auto q = p.orientation;
        f << '[' << p.position.x << ',' << p.position.y << ',' << p.position.z << ',' << q.x << ','
          << q.y << ',' << q.z << ',' << q.w << ']';
    }
    static void location(std::ostream& f, const Location& l) {
        f << "{\"flags\":" << l.flags << ",\"pose\":";
        if (usable(l.flags))
            pose(f, l.pose);
        else
            f << "null";
        f << ",\"linear_m_s\":";
        if (l.velocity.velocityFlags & XR_SPACE_VELOCITY_LINEAR_VALID_BIT)
            vec(f, l.velocity.linearVelocity);
        else
            f << "null";
        f << ",\"angular_rad_s\":";
        if (l.velocity.velocityFlags & XR_SPACE_VELOCITY_ANGULAR_VALID_BIT)
            vec(f, l.velocity.angularVelocity);
        else
            f << "null";
        f << '}';
    }
    void start(const std::string& dir) {
        std::string name = dir + "/session-" + std::to_string(std::time(nullptr)) + "-" +
                           std::to_string(uint64_t(now() * 1000)) + ".jsonl";
        FILE* out = std::fopen(name.c_str(), "wx");
        if (!out) {
            failed = true;
            return;
        }
        ending = false;
        dropped = 0;
        recordingEpoch = 0;
        writer = std::thread([this, out]() {
            for (;;) {
                std::unique_lock<std::mutex> lock(guard);
                wake.wait(lock, [this] { return ending || !queue.empty(); });
                if (ending && queue.empty())
                    break;
                auto text = std::move(queue.front());
                queue.pop_front();
                lock.unlock();
                if (std::fwrite(text.data(), 1, text.size(), out) != text.size())
                    failed = true;
            }
            std::fprintf(out, "{\"event\":\"end\",\"dropped\":%u}\n", dropped);
            if (std::fclose(out) != 0)
                failed = true;
        });
    }

  public:
    ~Capture() { stop(); }
    void stop() {
        if (writer.joinable()) {
            {
                std::lock_guard<std::mutex> lock(guard);
                ending = true;
            }
            wake.notify_one();
            writer.join();
        }
    }
    void submit(Java& java, Workcell& a, const Observations& o, const Pose& origin, uint64_t frame,
                uint64_t submittedNs, int width, int height) {
        if (!a.recording) {
            stop();
            return;
        }
        if (!writer.joinable())
            start(java.dir);
        if (failed) {
            stop();
            a.recording = false;
            failed = false;
            PRERR("Capture stopped: storage unavailable");
            return;
        }
        std::ostringstream f;
        f.imbue(std::locale::classic());
        f << std::setprecision(9);
        if (recordingEpoch != a.epoch) {
            f << "{\"event\":\"bind\",\"schema\":1,\"epoch\":" << a.epoch << ",\"pack\":\""
              << a.robot().id << "\",\"fingerprint\":\"" << a.robot().fingerprint
              << "\",\"backend\":\"" << (a.host ? (a.link.newton ? "newton" : "host") : "bench")
              << "\",\"eye_px\":[" << width << ',' << height << "],\"dt_s\":0.002}\n";
        }
        auto& state = a.state;
        f << "{\"event\":\"frame\",\"epoch\":" << a.epoch << ",\"frame\":" << frame
          << ",\"sample_monotonic_ns\":" << o.sampleNs << ",\"predicted_xr_time\":" << o.predicted
          << ",\"submitted_monotonic_ns\":" << submittedNs << ",\"view_flags\":" << o.viewFlags
          << ",\"origin\":[" << origin.p.x << ',' << origin.p.y << ',' << origin.p.z << ','
          << origin.r.x << ',' << origin.r.y << ',' << origin.r.z << ',' << origin.r.w
          << "],\"head\":";
        location(f, o.head);
        f << ",\"eyes\":[";
        for (int i = 0; i < 2; ++i) {
            if (i)
                f << ',';
            auto& v = o.eyes[i];
            f << "{\"pose\":";
            pose(f, v.pose);
            f << ",\"fov_rad\":[" << v.fov.angleLeft << ',' << v.fov.angleRight << ','
              << v.fov.angleDown << ',' << v.fov.angleUp << "]}";
        }
        f << "],\"inputs\":[";
        for (int i = 0; i < 2; ++i) {
            if (i)
                f << ',';
            auto& d = o.device[i];
            f << "{\"aim\":";
            location(f, d.aim);
            f << ",\"grip\":";
            location(f, d.grip);
            f << ",\"trigger\":[" << d.triggerActive << ',' << d.trigger << ',' << d.triggerTime
              << "],\"squeeze\":[" << d.squeezeActive << ',' << d.squeeze << ',' << d.squeezeTime
              << "],\"stick\":[" << d.sx << ',' << d.sy << "],\"buttons\":[" << d.primary << ','
              << d.secondary << "],\"hand\":";
            if (!d.handActive)
                f << "null";
            else {
                f << '[';
                for (int j = 0; j < XR_HAND_JOINT_COUNT_EXT; ++j) {
                    if (j)
                        f << ',';
                    auto& location = d.joints[j];
                    f << '[' << location.locationFlags << ',';
                    if (usable(location.locationFlags))
                        pose(f, location.pose);
                    else
                        f << "null";
                    f << ',' << location.radius << ']';
                }
                f << ']';
            }
            f << '}';
        }
        f << "],\"seq\":" << a.link.received << ",\"step\":" << state.step
          << ",\"mode\":" << int(a.mode) << ",\"active\":" << a.active
          << ",\"engaged\":" << a.engaged << ",\"paused\":" << a.paused << ",\"arms\":[";
        for (int i = 0; i < a.robot().arms; ++i) {
            if (i)
                f << ',';
            auto& arm = state.arms[i];
            auto& cmd = a.target.arms[i];
            f << "{\"target\":[" << cmd.p.x << ',' << cmd.p.y << ',' << cmd.p.z << ',' << cmd.close
              << "],\"q\":[";
            for (int j = 0; j < a.robot().dof(); ++j)
                f << arm.q[j] << ',';
            f << arm.q[5] << ',' << arm.q[6] << "],\"normal_N\":[" << arm.normal[0] << ','
              << arm.normal[1] << "]}";
        }
        auto p = state.cube;
        f << "],\"cube\":[" << p.p.x << ',' << p.p.y << ',' << p.p.z << ',' << p.r.x << ',' << p.r.y
          << ',' << p.r.z << ',' << p.r.w << "],\"grounded\":" << state.grounded
          << ",\"success\":" << a.score.success << ",\"dropped\":" << dropped << "}\n";
        auto text = f.str();
        std::lock_guard<std::mutex> lock(guard);
        if (queue.size() >= 180) {
            ++dropped;
            return;
        }
        recordingEpoch = a.epoch;
        queue.push_back(std::move(text));
        wake.notify_one();
    }
};
} // namespace headset
