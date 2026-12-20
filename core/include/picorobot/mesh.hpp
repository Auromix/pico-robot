#pragma once
#include "pack.hpp"
#include <cstring>
#include <vector>

namespace pr {
struct RigVertex {
    Vec point, normal;
    std::array<uint8_t, 4> color{};
    float joint{};
    std::array<uint8_t, 3> coating{104, 22, 0};
};
struct Section {
    unsigned link, vertex, vertexCount, first, indexCount;
};
struct Visual {
    std::vector<RigVertex> vertices;
    std::vector<uint32_t> indices;
    std::vector<Section> sections;
    bool read(const Robot& robot, const uint8_t* bytes, size_t length) {
        if (!robot.rig || !bytes || length < 8 || length > 32 * 1024 * 1024 ||
            (std::memcmp(bytes, "PRM", 3) || bytes[3] < '1' || bytes[3] > '3'))
            return false;
        const bool occlusion = bytes[3] >= '2';
        const bool surface = bytes[3] == '3';
        const size_t stride = surface ? 16u : (occlusion ? 13u : 12u);
        const uint8_t* cur = bytes + 4;
        const uint8_t* end = bytes + length;
        auto word = [&]() {
            uint32_t x;
            std::memcpy(&x, cur, 4);
            cur += 4;
            return x;
        };
        auto point = [&]() {
            Vec x;
            std::memcpy(&x, cur, 12);
            cur += 12;
            return x;
        };
        auto index = [&]() {
            uint16_t x;
            std::memcpy(&x, cur, 2);
            cur += 2;
            return x;
        };
        auto count = word();
        if (!count || count > unsigned(robot.rig->count))
            return false;
        Visual result;
        for (uint32_t j = 0; j < count; ++j) {
            if (end - cur < 36)
                return false;
            unsigned link = word(), n = word(), m = word();
            if (link >= unsigned(robot.rig->count) || !n || n > 65535 || !m || m > 1500000 ||
                m % 3 || (j && link <= result.sections.back().link) ||
                size_t(end - cur) < 24 + n * stride + m * 2)
                return false;
            Vec low = point(), span = point();
            if (!low.valid() || !span.valid() || low.norm() > 10 || span.norm() > 10 ||
                span.x <= 0 || span.y <= 0 || span.z <= 0)
                return false;
            const auto offset = unsigned(result.vertices.size());
            result.sections.push_back({link, offset, n, unsigned(result.indices.size()), m});
            for (unsigned k = 0; k < n; ++k) {
                Vec p = {index() * span.x, index() * span.y, index() * span.z};
                Vec normal = {float(int8_t(cur[0])), float(int8_t(cur[1])), float(int8_t(cur[2]))};
                if (normal.norm() < 1)
                    normal = up;
                result.vertices.push_back(
                    {low + p / 65535.f,
                     normal.normalized(),
                     {cur[3], cur[4], cur[5], occlusion ? cur[6] : uint8_t(255)},
                     float(link + 1)});
                if (surface)
                    result.vertices.back().coating = {cur[7], cur[8], cur[9]};
                cur += stride - 6;
            }
            for (unsigned k = 0; k < m; ++k) {
                auto i = index();
                if (i >= n)
                    return false;
                result.indices.push_back(offset + i);
            }
        }
        if (cur != end)
            return false;
        *this = std::move(result);
        return true;
    }
};
} // namespace pr
