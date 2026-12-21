// A pack is a read-only blueprint. Layout and running simulation own independent poses.
#pragma once
#include "math.hpp"
#include <string_view>
namespace pr {
constexpr int maxObjects = 48, maxAreas = 24;
enum class Constraint { Free, Fixed, Hinge, Slide, Ball };
struct Patch {
    Vec center;
    float width, depth;
    bool exists() const { return width > 0 && depth > 0; }
};
struct Area {
    std::string_view id, name, en;
    Vec eye;
    float yaw;
    Patch worktop, floor;
};
// Optional surfaces share the rigid body's transform but carry no contacts.
struct Decoration {
    std::string_view remove, attach, removeEn, attachEn;
    std::string_view surfaces[8];
    bool exists() const { return !surfaces[0].empty(); }
    unsigned match(std::string_view surface) const {
        for (int i = 0; i < 8 && !surfaces[i].empty(); ++i)
            if (surface == surfaces[i])
                return 1u << i;
        return 0;
    }
    unsigned mask() const {
        unsigned value = 0;
        for (int i = 0; i < 8 && !surfaces[i].empty(); ++i)
            value |= 1u << i;
        return value;
    }
};
struct Item {
    std::string_view id, asset, name, en;
    Constraint motion;
    int area;
    bool onFloor;
    Vec size;
    Pose base;
    float yaw;
    Vec pivot, axis;
    float lo, hi, force, mass;
    bool sprung, rectangular;
    Decoration decoration{};
    bool movable() const { return motion == Constraint::Free; }
    bool driven() const {
        return motion == Constraint::Hinge || motion == Constraint::Slide ||
               motion == Constraint::Ball;
    }
};
struct Obstacle {
    Pose pose;
    Vec size;
};
struct World {
    std::string_view id, name, en, fingerprint;
    const Area* areas;
    const Item* items;
    int stops, count, initial;
    float areaM2;
    Vec gravity;
    const Obstacle* obstacles;
    int obstacleCount;
    float floorZ;
    const Patch& patch(int index, int area) const {
        return items[index].onFloor ? areas[area].floor : areas[area].worktop;
    }
    int find(std::string_view key) const {
        for (int i = 0; i < count; ++i)
            if (items[i].id == key)
                return i;
        return -1;
    }
};
} // namespace pr
#include "worlds.hpp"
