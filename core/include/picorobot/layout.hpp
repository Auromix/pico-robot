#pragma once
#include "wire.hpp"
#include <vector>

namespace pr {
constexpr int worldCount = sizeof(worlds) / sizeof(World);
struct Ray {
    Vec from, dir;
    Vec at(float depth) const { return from + dir * depth; }
    float plane(float z) const {
        if (std::abs(dir.z) < .0001f)
            return -1;
        return (z - from.z) / dir.z;
    }
    float box(Pose frame, Vec size, float margin = 0) const {
        Pose inv = frame.inverse();
        Vec p = inv.point(from), d = inv.r.rotate(dir);
        float nearT = 0, farT = 100;
        for (Vec axis : {right, forward, up}) {
            float o = p.dot(axis), a = d.dot(axis), h = .5f * size.dot(axis) + margin;
            if (std::abs(a) < .00001f) {
                if (std::abs(o) > h)
                    return -1;
                continue;
            }
            float low = (-h - o) / a, high = (h - o) / a;
            nearT = std::max(nearT, std::min(low, high));
            farT = std::min(farT, std::max(low, high));
            if (nearT > farT)
                return -1;
        }
        return nearT;
    }
    float obstruction(const World& w, float maxDepth = 8) const {
        for (int i = 0; i < w.obstacleCount; ++i) {
            const auto& obj = w.obstacles[i];
            float t = box(obj.pose, obj.size);
            if (t >= 0 && t < maxDepth)
                maxDepth = t;
        }
        return maxDepth;
    }
};
inline Vec extent(const Item& o, float yaw) {
    if (!o.rectangular)
        return o.size;
    float c = std::abs(std::cos(yaw)), s = std::abs(std::sin(yaw));
    return {o.size.x * c + o.size.y * s, o.size.x * s + o.size.y * c, o.size.z};
}
inline bool overlaps(Vec a, Vec sa, Vec b, Vec sb) {
    Vec d = a - b, total = sa + sb;
    return 2 * std::abs(d.z) < total.z - .0005f && 2 * std::abs(d.x) < total.x - .0001f &&
           2 * std::abs(d.y) < total.y - .0001f;
}
inline bool inside(const Patch& a, Vec p, Vec size = {}) {
    return a.exists() && std::abs(p.x - a.center.x) * 2 + size.x <= a.width + .0001f &&
           std::abs(p.y - a.center.y) * 2 + size.y <= a.depth + .0001f;
}
inline bool fits(const World& w, const Layout& layout, int index, const Placement& next) {
    if (index < 0 || index >= w.count || !w.items[index].movable() || next.area < 0 ||
        next.area >= w.stops || !next.pose.valid() || !std::isfinite(next.yaw))
        return false;
    const Patch& a = w.patch(index, next.area);
    Vec p = next.pose.p, size = extent(w.items[index], next.yaw);
    if (std::abs(p.z - size.z * .5f - a.center.z) > .00012f || !inside(a, p, size))
        return false;
    for (int j = 0; j < w.count; ++j) {
        if (j == index)
            continue;
        const auto& b = layout[j];
        if (overlaps(p, size, b.pose.p, extent(w.items[j], b.yaw)))
            return false;
    }
    // Conservative projection into each collider's local axes. This also covers
    // tilted backs of sofas and prevents placing loose items inside walls.
    for (int j = 0; j < w.obstacleCount; ++j) {
        const auto& b = w.obstacles[j];
        auto projected = [&](Vec axis) {
            Vec v = b.pose.r.rotate(axis);
            return std::abs(v.x) * size.x + std::abs(v.y) * size.y + std::abs(v.z) * size.z;
        };
        if (overlaps(b.pose.inverse().point(p),
                     {projected(right), projected(forward), projected(up)}, {}, b.size))
            return false;
    }
    return true;
}
inline Placement place(const World& w, int i, int area, float x, float y, float yaw) {
    float z = w.patch(i, area).center.z + .5f * w.items[i].size.z;
    yaw = std::remainder(yaw, 2 * pi);
    return {area, {{x, y, z}, Quat::axis(up, yaw)}, yaw};
}
inline std::string encode(const World& w, const Layout& layout) {
    // Keep old layouts byte compatible until an optional dressing is removed.
    bool extras = false;
    for (int i = 0; i < w.count; ++i)
        extras |= w.items[i].movable() && layout[i].detached;
    std::string s = std::string(extras ? "PRL2 " : "PRL1 ") + std::string(w.fingerprint);
    for (int i = 0; i < w.count; ++i) {
        if (!w.items[i].movable())
            continue;
        auto& row = layout[i];
        s += " " + std::string(w.items[i].id) + " " + std::to_string(row.area);
        wire::add(s, row.pose.p.x);
        wire::add(s, row.pose.p.y);
        wire::add(s, row.yaw);
        if (extras)
            s += row.detached ? " 1" : " 0";
    }
    return s;
}
inline bool decode(const World& w, const std::string& s, Layout& dest) {
    if (s.empty() || s.size() > 16384 || s.find('\0') != std::string::npos)
        return false;
    wire::Tokens t(s.c_str());
    auto format = t.token();
    if ((format != "PRL1" && format != "PRL2") || t.token() != w.fingerprint)
        return false;
    Layout next = initial(w);
    for (int i = 0; i < w.count; ++i) {
        if (!w.items[i].movable())
            continue;
        if (t.token() != w.items[i].id)
            return false;
        auto a = t.integer();
        if (a >= uint64_t(w.stops))
            return false;
        float x = t.real(-150, 150), y = t.real(-150, 150), yaw = t.real(-3.15f, 3.15f);
        next[i] = place(w, i, int(a), x, y, yaw);
        if (format == "PRL2") {
            auto flag = t.token();
            if (flag != "0" && (flag != "1" || !w.items[i].decoration.exists()))
                return false;
            next[i].detached = flag == "1";
        }
    }
    if (!t.done())
        return false;
    for (int i = 0; i < w.count; ++i)
        if (w.items[i].movable() && !fits(w, next, i, next[i]))
            return false;
    dest = next;
    return true;
}
class Editor {
  public:
    int selected = -1;
    Layout draft{};
    bool editing = false, invalid = false, preview = false;
    Placement candidate{};
    std::vector<Layout> previous, following;
    void open(const Layout& saved) {
        draft = saved;
        editing = true;
        selected = -1;
        previous.clear();
        following.clear();
        cancelMove();
    }
    void close() {
        editing = false;
        selected = -1;
        cancelMove();
        previous.clear();
        following.clear();
    }
    void cancelMove() { invalid = preview = false; }
    void checkpoint() {
        if (previous.size() >= 40)
            previous.erase(previous.begin());
        previous.push_back(draft);
        following.clear();
    }
    bool undo(bool redo = false) {
        auto& src = redo ? following : previous;
        auto& dst = redo ? previous : following;
        if (src.empty())
            return false;
        cancelMove();
        dst.push_back(draft);
        draft = src.back();
        src.pop_back();
        return true;
    }
    bool pick(const World& w, int i) {
        if (!editing || i < 0 || i >= w.count || !w.items[i].movable())
            return false;
        selected = i;
        cancelMove();
        return true;
    }
    bool toggleDecoration(const World& w) {
        if (!editing || selected < 0 || selected >= w.count ||
            !w.items[selected].decoration.exists())
            return false;
        cancelMove();
        checkpoint();
        draft[selected].detached = !draft[selected].detached;
        return true;
    }
    bool propose(const World& w, int area, Vec p, float yaw) {
        if (!editing || selected < 0 || area < 0 || area >= w.stops)
            return false;
        candidate = place(w, selected, area, p.x, p.y, yaw);
        candidate.detached = draft[selected].detached;
        preview = true;
        invalid = !fits(w, draft, selected, candidate);
        return !invalid;
    }
    bool accept() {
        if (!preview || invalid || selected < 0) {
            cancelMove();
            return false;
        }
        checkpoint();
        draft[selected] = candidate;
        cancelMove();
        return true;
    }
    bool nudge(const World& w, Vec d = {}, float angle = 0) {
        if (selected < 0)
            return false;
        const Placement& row = draft[selected];
        propose(w, row.area, row.pose.p + d, row.yaw + angle);
        return accept();
    }
    bool sendTo(const World& w, int area) {
        if (selected < 0 || area < 0 || area >= w.stops)
            return false;
        const Patch& patch = w.patch(selected, area);
        if (!patch.exists())
            return false;
        // Search outward from the centre at relative spacings, without making
        // assumptions about room names, item types, or units other than metres.
        for (int ring = 0; ring <= 12; ++ring)
            for (int j = -ring; j <= ring; ++j)
                for (int i = -ring; i <= ring; ++i) {
                    if (std::max(std::abs(i), std::abs(j)) != ring)
                        continue;
                    auto p = patch.center + Vec{i * patch.width / 24, j * patch.depth / 24, 0};
                    if (propose(w, area, p, draft[selected].yaw))
                        return accept();
                }
        cancelMove();
        return false;
    }
    void restore(const World& w) {
        checkpoint();
        draft = initial(w);
        cancelMove();
    }
    Pose pose(int i) const {
        return preview && selected == i && !invalid ? candidate.pose : draft[i].pose;
    }
};
} // namespace pr
