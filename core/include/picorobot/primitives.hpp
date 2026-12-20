#pragma once
#include "math.hpp"
#include <vector>
namespace pr {
struct Vertex {
    Vec p, n;
};
struct Geometry {
    std::vector<Vertex> vertices;
    std::vector<uint16_t> indices;
    void quad(uint16_t a, uint16_t b, uint16_t c, uint16_t d) {
        indices.insert(indices.end(), {a, b, c, a, c, d});
    }
    void cube(bool rounded) {
        // Subdivide only the edge bands, leaving a large planar centre on every face.
        float f[] = {-.5f, -.46485f, -.38f, .38f, .46485f, .5f};
        int count = rounded ? 6 : 2;
        for (Vec z : {right, -right, forward, -forward, up, -up}) {
            Vec x = (std::abs(z.z) > .5f ? right : up).cross(z), y = z.cross(x);
            auto start = uint16_t(vertices.size());
            for (int j = 0; j < count; ++j)
                for (int i = 0; i < count; ++i) {
                    Vec p =
                        z * .5f + x * (rounded ? f[i] : i - .5f) + y * (rounded ? f[j] : j - .5f);
                    Vec v{bounded(p.x, -.38f, .38f), bounded(p.y, -.38f, .38f),
                          bounded(p.z, -.38f, .38f)};
                    Vec normal = (p - v).normalized();
                    vertices.push_back(rounded ? Vertex{v + normal * .12f, normal} : Vertex{p, z});
                    if (i && j) {
                        uint16_t k = start + count * j + i;
                        quad(k - count - 1, k - count, k, k - 1);
                    }
                }
        }
    }
    void round(bool sphere) {
        constexpr int sides = 24;
        struct Row {
            float radius, height, nx, nz;
        };
        std::vector<Row> rows;
        if (sphere) {
            for (int i = 0; i <= 12; ++i) {
                float t = pi * (i / 12.f - .5f);
                rows.push_back({.5f * std::cos(t), .5f * std::sin(t), std::cos(t), std::sin(t)});
            }
        } else
            rows = {{0, -.5f, 0, -1},    {.468f, -.5f, 0, -1}, {.493f, -.49f, .70f, -.70f},
                    {.5f, -.462f, 1, 0}, {.5f, .462f, 1, 0},   {.493f, .49f, .70f, .70f},
                    {.468f, .5f, 0, 1},  {0, .5f, 0, 1}};
        for (int j = 0; j < int(rows.size()); ++j) {
            for (int i = 0; i <= sides; ++i) {
                float a = i * (2 * pi / sides);
                Vec dir{std::cos(a), std::sin(a), 0};
                auto row = rows[j];
                vertices.push_back(
                    {dir * row.radius + up * row.height, dir * row.nx + up * row.nz});
                if (j && i) {
                    auto k = uint16_t(vertices.size() - 1);
                    quad(k - sides - 2, k - sides - 1, k, k - 1);
                }
            }
        }
    }
};
} // namespace pr
