// Optional room visibility for a stereo view. Only drawn, opaque surfaces
// can hide another mesh. Collision boxes never participate in this decision.
#pragma once
#include "environment.hpp"
#include <map>

namespace pr {
struct ViewBounds {
    Vec lo, hi;
    bool valid() const {
        return lo.valid() && hi.valid() && lo.x <= hi.x && lo.y <= hi.y && lo.z <= hi.z;
    }
};

class Partitions {
    struct Wall {
        bool alongX; // spans X, depth measured on Y
        float plane, normal, left, right, bottom, top;
        float depth(Vec p) const { return normal * ((alongX ? p.y : p.x) - plane); }
        float side(Vec p) const { return alongX ? p.x : p.y; }
    };
    struct Active {
        Wall wall;
        float nearEye, farEye, low, high;
    };

    std::vector<Wall> walls;
    std::vector<Active> active;
    Vec sample{};
    bool ready = false;

    // These are lower bounds on the patch of solid wall we use. A miss
    // simply leaves the geometry visible for the engine's own frustum test.
    static bool panel(Vec a, Vec b, Vec c, Wall& w, int& missing) {
        float z0 = std::min({a.z, b.z, c.z}), z1 = std::max({a.z, b.z, c.z});
        if (z1 - z0 < 2.f)
            return false;
        w.alongX = a.y == b.y && b.y == c.y;
        if (!w.alongX && !(a.x == b.x && b.x == c.x))
            return false;
        float u0 = std::min({w.side(a), w.side(b), w.side(c)});
        float u1 = std::max({w.side(a), w.side(b), w.side(c)});
        if (u1 - u0 < .24f)
            return false;
        unsigned corners = 0;
        for (Vec v : {a, b, c}) {
            const float u = w.side(v);
            if ((u != u0 && u != u1) || (v.z != z0 && v.z != z1))
                return false;
            const int k = int(u == u1) + 2 * int(v.z == z1);
            if (corners & (1u << k))
                return false;
            corners |= 1u << k;
        }
        // Three distinct corners. The complement in the second triangle
        // must be the opposite corner, not just any unshared vertex.
        missing = corners == 14 ? 0 : corners == 13 ? 1 : corners == 11 ? 2 : 3;
        Vec n = (b - a).cross(c - a);
        w.normal = (w.alongX ? n.y : n.x) > 0 ? 1.f : -1.f;
        w.plane = w.alongX ? a.y : a.x;
        w.left = u0 + .005f;
        w.right = u1 - .005f;
        w.bottom = z0 + .005f;
        w.top = z1 - .005f;
        return true;
    }

    bool covered(ViewBounds box, unsigned levels) const {
        bool canSplit = false;
        for (const auto& face : active) {
            const auto& w = face.wall;
            float a = -w.depth(box.lo), b = -w.depth(box.hi);
            const float farDepth = std::max(a, b), nearDepth = std::min(a, b);
            if (farDepth <= .003f)
                continue;
            const float left = w.side(box.lo), rightEdge = w.side(box.hi);
            if (std::min(face.low, left) >= w.right || std::max(face.high, rightEdge) <= w.left)
                continue;
            canSplit = true;
            if (nearDepth <= .003f)
                continue;
            // Intersect *every* segment between the padded eye box and
            // the target bounds with this wall. Segment fraction increases
            // with eye depth and decreases with target depth. The projected
            // interval at each extreme bounds all intermediate fractions.
            const auto inside = [&](float t) {
                float k = 1.f - t;
                return k * face.low + t * left > w.left &&
                       k * face.high + t * rightEdge < w.right &&
                       k * (sample.z - radius) + t * box.lo.z > w.bottom &&
                       k * (sample.z + radius) + t * box.hi.z < w.top;
            };
            if (inside(face.nearEye / (face.nearEye + farDepth)) &&
                inside(face.farEye / (face.farEye + nearDepth)))
                return true;
        }
        // Multiple partitions can jointly shield a room. Never assume a
        // doorway is closed just because all eight sight lines miss it.
        if (!canSplit || !levels)
            return false;
        Vec size = box.hi - box.lo;
        if (std::max(size.x, size.y) < .24f)
            return false;
        auto second = box;
        if (size.x >= size.y)
            second.lo.x = box.hi.x = (box.hi.x + box.lo.x) * .5f;
        else
            second.lo.y = box.hi.y = (box.hi.y + box.lo.y) * .5f;
        return covered(box, levels - 1) && covered(second, levels - 1);
    }

  public:
    // Reserve 125 mm per side for stereo eye offsets and late head updates
    // even when reusing the last cut for a 35 mm movement of the head centre.
    static constexpr float radius = .16f;
    static constexpr float movement = .035f;
    size_t count() const { return walls.size(); }

    void build(const Environment& room) {
        walls.clear();
        active.clear();
        ready = false;
        for (const Batch& batch : room.batches) {
            if (batch.item != -1 || batch.kind != 0)
                continue;
            auto at = [&](size_t i) { return batch.vertices[batch.indices[i]].p; };
            // Bevel triangulation may interleave the two halves of a wall.
            // Match exact coordinates and orientation, never nearby vertices.
            std::map<std::array<float, 7>, unsigned> faces;
            for (size_t i = 0; i + 2 < batch.indices.size(); i += 3) {
                Wall current{};
                int missing = -1;
                if (!panel(at(i), at(i + 1), at(i + 2), current, missing))
                    continue;
                auto& mask = faces[{float(current.alongX), current.normal, current.plane,
                                    current.left, current.right, current.bottom, current.top}];
                if (mask != 15u && (mask & (1u << (missing ^ 3)))) {
                    walls.push_back(current);
                    mask = 15u;
                    if (walls.size() == 128)
                        return;
                }
                mask |= 1u << missing;
                if (faces.size() == 1024)
                    break;
            }
        }
    }

    bool update(Vec eye) {
        if (ready && (eye - sample).norm() < movement)
            return false;
        sample = eye;
        ready = eye.valid();
        active.clear();
        if (ready) {
            for (const auto& wall : walls) {
                float depth = wall.depth(eye);
                if (depth > radius + .20f)
                    active.push_back({wall, depth - radius, depth + radius, wall.side(eye) - radius,
                                      wall.side(eye) + radius});
            }
        }
        return true;
    }

    bool hides(ViewBounds box) const {
        if (!ready || active.empty() || !box.valid() ||
            (sample.x >= box.lo.x - radius && sample.x <= box.hi.x + radius &&
             sample.y >= box.lo.y - radius && sample.y <= box.hi.y + radius))
            return false;
        return covered(box, 6);
    }
};
} // namespace pr
