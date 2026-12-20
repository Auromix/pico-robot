// Trilinear interpolation of per-room irradiance in scene coordinates.
// Each record stores the average RGB, first-order X/Y/Z terms and a sun vector.
#pragma once
#include "world.hpp"
#include <cstring>
#include <vector>

namespace pr {
struct LightVolume {
    using Sample = std::array<float, 20>;
    using Voxel = std::array<int16_t, 15>;
    struct Grid {
        uint32_t counts[3]{};
        Vec origin, step;
    } grid;
    static_assert(sizeof(Grid) == 36 && sizeof(Voxel) == 30);
    std::vector<Voxel> cells;
    bool read(const World& world, const uint8_t* bytes, size_t size) {
        if (!bytes || size < 64 || size > 64 + 250000 * sizeof(Voxel) ||
            std::memcmp(bytes, "PRL2", 4) || world.fingerprint.size() != 24 ||
            std::memcmp(bytes + 4, world.fingerprint.data(), 24))
            return false;
        Grid shape;
        std::memcpy(&shape, bytes + 28, sizeof(Grid));
        size_t vertices = 1;
        for (auto n : shape.counts) {
            if (n < 2 || n > 2048 || (vertices *= n) > 250000)
                return false;
        }
        if (size != 64 + vertices * sizeof(Voxel) || !shape.origin.valid() ||
            shape.origin.norm() > 1000 || !shape.step.valid() || shape.step.norm() > 200 ||
            std::min({shape.step.x, shape.step.y, shape.step.z}) < .001f)
            return false;
        grid = shape;
        cells.resize(vertices);
        std::memcpy(cells.data(), bytes + 64, size - 64);
        return true;
    }
    Sample sample(Vec p) const {
        Sample result{};
        if (cells.empty() || !p.valid())
            return result;
        auto d = p - grid.origin;
        float v[] = {d.x / grid.step.x, d.y / grid.step.y, d.z / grid.step.z};
        size_t stride[] = {1, grid.counts[0], grid.counts[0] * grid.counts[1]};
        size_t start = 0;
        for (int i = 0; i < 3; i++) {
            float t = bounded(v[i], 0, float(grid.counts[i] - 1));
            auto index = std::min(uint32_t(t), grid.counts[i] - 2);
            v[i] = t - float(index);
            start += index * stride[i];
        }
        for (int corner = 0; corner < 8; corner++) {
            size_t id = start;
            float w = 1.f / 4096;
            for (int i = 0; i < 3; i++) {
                bool positive = (corner & (1 << i)) != 0;
                if (positive)
                    id += stride[i];
                w *= positive ? v[i] : 1 - v[i];
            }
            for (int j = 0; j < 15; j++)
                result[j + j / 3] += w * cells[id][j];
        }
        return result;
    }
};
} // namespace pr
