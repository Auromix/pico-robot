#pragma once
#include "model.hpp"
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
namespace pr::wire {
constexpr int port = 49371, maxSteps = 25;
constexpr size_t maxLine = 16384;
constexpr double lease = .25;
constexpr std::string_view version = "PR3";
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

inline void add(std::string& s, float x) {
    char b[40];
    int n = std::snprintf(b, sizeof(b), " %.9g", double(x));
    if (n > 0 && n < int(sizeof(b)))
        s.append(b, size_t(n));
}
inline void add(std::string& s, Vec p) {
    add(s, p.x);
    add(s, p.y);
    add(s, p.z);
}
inline void add(std::string& s, Pose p) {
    add(s, p.p);
    add(s, p.r.xyz());
    add(s, p.r.w);
}
inline std::string bindLine(const Robot& r, const World& w, uint64_t epoch, const Layout& points) {
    int count = 0;
    for (int i = 0; i < w.count; ++i)
        if (w.items[i].movable())
            ++count;
    std::string s = "PR3 B " + std::to_string(epoch) + " " + std::string(r.id) + " " +
                    std::string(r.fingerprint) + " " + std::string(w.id) + " " +
                    std::string(w.fingerprint) + " " + std::to_string(count);
    for (int i = 0; i < w.count; ++i)
        if (w.items[i].movable()) {
            s += " " + std::to_string(i);
            add(s, points[i].pose);
        }
    return s + "\n";
}
inline std::string commandLine(const Robot& r, uint64_t epoch, uint64_t seq, int steps, int arm,
                               bool policy, const Command& c, const BodyInput& body = BodyInput{}) {
    std::string s = "PR3 C " + std::to_string(epoch) + " " + std::to_string(seq) + " " +
                    std::to_string(steps) + " " + std::to_string(arm) + (policy ? " 1 " : " 0 ") +
                    std::to_string(body.mask);
    s.reserve(512);
    for (int i = 0; i < BodyInput::Count; ++i)
        if (body.valid(i))
            add(s, body.poses[i]);
    for (int i = 0; i < r.arms; ++i) {
        auto& t = c.arms[i];
        s += t.space == Space::Joint ? " J" : " T";
        add(s, t.close);
        if (t.space == Space::Joint)
            for (int j = 0; j < r.dof(i); ++j)
                add(s, t.joints[j]);
        else
            add(s, Pose{t.p, t.r});
    }
    s += " " + std::to_string(c.action.item + 1);
    add(s, c.action.value);
    add(s, c.action.point);
    return s + "\n";
}
inline bool accept(const char* line, const Robot& r, const World& w, uint64_t epoch, bool& plugin,
                   bool& newton) {
    Tokens t(line);
    if (t.token() != version || t.token() != "A" || t.integer() != epoch ||
        t.token() != r.fingerprint || t.token() != w.fingerprint)
        return false;
    auto p = t.integer(), n = t.integer();
    if (!t.done() || p > 1 || n > 1)
        return false;
    plugin = p == 1;
    newton = n == 1;
    return true;
}
inline bool snapshot(const char* line, const Robot& r, const World& w, uint64_t epoch, uint64_t seq,
                     uint64_t step, State& out) {
    Tokens t(line);
    if (t.token() != version || t.token() != "S" || t.integer() != epoch || t.integer() != seq ||
        t.integer() != step)
        return false;
    State next{};
    next.step = step;
    for (int a = 0; a < r.arms; ++a) {
        auto& arm = next.arms[a];
        for (int j = 0; j < r.dof(a); ++j) {
            auto limit = r.limitAt(a, j);
            arm.q[j] = t.real(limit.low - .075f, limit.high + .075f);
        }
        arm.q[7] = t.real(-.015f, .055f);
        arm.q[8] = t.real(-.015f, .055f);
        arm.normal[0] = t.real(0, 50000);
        arm.normal[1] = t.real(0, 50000);
    }
    for (int i = 0; i < w.count; ++i) {
        auto& b = next.objects[i];
        b.pose.p = {t.real(-150, 150), t.real(-150, 150), t.real(-150, 150)};
        b.pose.r = {t.real(-1.01f, 1.01f), t.real(-1.01f, 1.01f), t.real(-1.01f, 1.01f),
                    t.real(-1.01f, 1.01f)};
        b.value = t.real(-200, 200);
        if (!b.pose.valid())
            return false;
    }
    if (!t.done())
        return false;
    out = next;
    return true;
}
} // namespace pr::wire
