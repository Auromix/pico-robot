#pragma once
#include "model.hpp"
#include "policy.hpp"
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

namespace pr::wire {
constexpr int port = 49371;
constexpr size_t maxLine = 1024;
constexpr double lease = .20;
constexpr std::string_view version = "PR1";

class Tokens {
    const char* cursor;
    bool ok = true;

  public:
    explicit Tokens(const char* text) : cursor(text) {}
    std::string_view token() {
        const char* begin = cursor;
        while (*cursor != ' ' && *cursor != '\0')
            ++cursor;
        std::string_view s(begin, size_t(cursor - begin));
        if (*cursor == ' ')
            ++cursor;
        if (s.empty())
            ok = false;
        return s;
    }
    uint64_t integer() {
        uint64_t n = 0;
        auto s = token();
        if (s.size() > 18)
            ok = false;
        for (char c : s) {
            if (c < '0' || c > '9') {
                ok = false;
                break;
            }
            n = 10 * n + uint64_t(c - '0');
        }
        return n;
    }
    float real(float low, float high) {
        auto s = token();
        if (s.empty() || s.size() > 32) {
            ok = false;
            return 0;
        }
        char* end = nullptr;
        float n = std::strtof(s.data(), &end);
        if (end != s.data() + s.size() || !(n >= low && n <= high))
            ok = false;
        return n;
    }
    bool done() const { return ok && !*cursor; }
};
inline std::string bindLine(const Robot& r, uint64_t epoch) {
    return "PR1 B " + std::to_string(epoch) + " " + std::string(r.id) + " " +
           std::string(r.fingerprint) + "\n";
}
inline std::string commandLine(const Robot& r, uint64_t epoch, uint64_t seq, Mode mode, int active,
                               bool play, bool enable, const Command& c) {
    std::string text = "PR1 C " + std::to_string(epoch) + " " + std::to_string(seq) + " " +
                       std::to_string(int(mode)) + " " + std::to_string(active) + " " +
                       (play ? "1 " : "0 ") + (enable ? "1" : "0");
    for (int i = 0; i < r.arms; ++i) {
        auto& t = c.arms[i];
        char part[144];
        std::snprintf(part, sizeof(part), " %.8g %.8g %.8g %.8g", t.p.x, t.p.y, t.p.z, t.close);
        text += part;
    }
    return text + "\n";
}
inline bool accept(const char* text, const Robot& r, uint64_t epoch, bool& plugin, bool& newton) {
    Tokens s(text);
    if (s.token() != version || s.token() != "A" || s.integer() != epoch || s.token() != r.id ||
        s.token() != r.fingerprint)
        return false;
    uint64_t p = s.integer(), n = s.integer();
    if (p > 1 || n > 1 || !s.done())
        return false;
    plugin = p != 0;
    newton = n != 0;
    return true;
}
inline bool snapshot(const char* text, const Robot& r, uint64_t epoch, uint64_t seq, State& state) {
    Tokens s(text);
    if (s.token() != version || s.token() != "S" || s.integer() != epoch || s.integer() != seq)
        return false;
    State sample{};
    sample.step = s.integer();
    auto table = s.integer();
    if (table > 1 || sample.step < state.step || sample.step - state.step > 128)
        return false;
    sample.grounded = table == 1;
    sample.cube.p = {s.real(-2, 2), s.real(-2, 2), s.real(-.8f, 2)};
    sample.cube.r = {s.real(-1.01f, 1.01f), s.real(-1.01f, 1.01f), s.real(-1.01f, 1.01f),
                     s.real(-1.01f, 1.01f)};
    sample.velocity = {s.real(-10, 10), s.real(-10, 10), s.real(-10, 10)};
    for (int i = 0; i < r.arms; ++i) {
        auto& a = sample.arms[i];
        for (int j = 0; j < r.dof(); ++j)
            a.q[j] = s.real(r.limits[j].low - .03f, r.limits[j].high + .03f);
        a.q[5] = s.real(-.005f, .045f);
        a.q[6] = s.real(-.005f, .045f);
        for (float& f : a.normal)
            f = s.real(0, 1e4f);
    }
    if (!s.done() || !sample.cube.valid())
        return false;
    state = sample;
    return true;
}
} // namespace pr::wire
