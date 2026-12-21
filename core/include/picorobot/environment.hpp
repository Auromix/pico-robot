#pragma once
#include "world.hpp"
#include <array>
#include <cstring>
#include <string>
#include <vector>

namespace pr {
// PRS1 is little-endian. It carries visual geometry only. Physics never derives
// contact shapes from tessellation, UV islands or the render hierarchy.
struct SurfaceVertex {
    Vec p;
    int8_t normal[3];
    uint8_t rough;
    float uv[4];
    uint8_t color[4];
};
static_assert(sizeof(SurfaceVertex) == 36);
struct Batch {
    int item = -1;
    uint32_t zone{}, kind{};
    std::string texture;
    std::array<float, 4> gain{};
    std::vector<SurfaceVertex> vertices;
    std::vector<uint32_t> indices;
};
struct Environment {
    std::vector<Batch> batches;
    uint32_t triangles = 0;
    bool read(const World& w, const uint8_t* data, size_t n) {
        if (!data || n < 32 || n > 128 * 1024 * 1024 || std::memcmp(data, "PRS1", 4) ||
            w.fingerprint.size() != 24 || std::memcmp(data + 4, w.fingerprint.data(), 24))
            return false;
        const auto* cur = data + 28;
        const auto* end = data + n;
        auto word = [&]() {
            uint32_t x;
            std::memcpy(&x, cur, 4);
            cur += 4;
            return x;
        };
        const auto count = word();
        if (!count || count > 4096 || w.count < 0 || w.count > maxObjects)
            return false;
        Environment next;
        std::array<bool, maxObjects> present{};
        std::array<unsigned, maxObjects> decoration{};
        for (uint32_t b = 0; b < count; b++) {
            if (end - cur < 68)
                return false;
            Batch part;
            part.item = int32_t(word());
            part.zone = word();
            part.kind = word();
            auto nv = word();
            if (part.item < -1 || part.item >= w.count || part.zone > 1024 || part.kind > 2 ||
                (part.kind != 2 && (part.item >= 0) != (part.kind == 1)) || !nv || nv > 1500000)
                return false;
            for (int i = 0; i < 32 && cur[i]; ++i) {
                auto c = cur[i];
                if (!(('a' <= c && c <= 'z') || ('A' <= c && c <= 'Z') || ('0' <= c && c <= '9') ||
                      c == '_'))
                    return false;
                part.texture.push_back(char(c));
            }
            if (part.texture.empty() || part.texture.size() == 32)
                return false;
            if (part.item >= 0) {
                auto flag = w.items[part.item].decoration.match(part.texture);
                if (flag)
                    decoration[part.item] |= flag;
                else
                    present[part.item] = true;
            }
            cur += 32;
            std::memcpy(part.gain.data(), cur, 16);
            cur += 16;
            for (auto x : part.gain)
                if (!(x >= 0 && x <= 256))
                    return false;
            auto ni = word();
            if (!ni || ni % 3 || ni > 6000000 ||
                size_t(end - cur) < nv * sizeof(SurfaceVertex) + ni * 4)
                return false;
            part.vertices.resize(nv);
            std::memcpy(part.vertices.data(), cur, nv * sizeof(SurfaceVertex));
            cur += nv * sizeof(SurfaceVertex);
            for (const auto& v : part.vertices) {
                if (!v.p.valid() || v.p.norm() > 2000)
                    return false;
                int length = 0;
                for (int8_t c : v.normal)
                    length += int(c) * int(c);
                if (length < 15000 || length > 17000)
                    return false;
                for (float x : v.uv)
                    if (!(std::abs(x) < 10000.f))
                        return false;
                if (!(v.uv[2] >= 0 && v.uv[2] <= 1 && v.uv[3] >= 0 && v.uv[3] <= 1))
                    return false;
            }
            part.indices.resize(ni);
            std::memcpy(part.indices.data(), cur, ni * 4);
            cur += ni * 4;
            for (auto v : part.indices)
                if (v >= nv)
                    return false;
            next.triangles += ni / 3;
            next.batches.push_back(std::move(part));
        }
        if (cur != end)
            return false;
        for (int i = 0; i < w.count; ++i)
            if (!present[i] || decoration[i] != w.items[i].decoration.mask())
                return false;
        *this = std::move(next);
        return true;
    }
};
} // namespace pr
