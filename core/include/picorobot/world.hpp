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
