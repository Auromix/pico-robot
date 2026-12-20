// Original tileable relief, diffuse and microsurface maps for the small objects.
// Rebuild from the repository root with a C++20 compiler and zlib.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>
#include <zlib.h>

namespace {
using Bytes = std::vector<uint8_t>;
constexpr int pixels = 512;
using Colour = std::array<double, 3>;
void word(Bytes& a, uint32_t w) {
    for (int b = 24; b >= 0; b -= 8)
        a.push_back(uint8_t(w >> b));
}
void chunk(Bytes& a, const char* kind, const Bytes& data) {
    word(a, uint32_t(data.size()));
    size_t pos = a.size();
    a.insert(a.end(), kind, kind + 4);
    a.insert(a.end(), data.begin(), data.end());
    word(a, crc32(0, a.data() + pos, uInt(a.size() - pos)));
}
template <class Sample> void save(const std::filesystem::path& path, Sample point) {
    Bytes raw;
    for (int j = 0; j < pixels; ++j) {
        raw.push_back(0);
        for (int i = 0; i < pixels; ++i) {
            auto c = point(i, j);
            for (double x : c)
                raw.push_back(uint8_t(std::clamp(std::lrint(x), 0L, 255L)));
        }
    }
    uLong n = compressBound(raw.size());
    Bytes z(n);
    if (compress2(z.data(), &n, raw.data(), raw.size(), 8) != Z_OK)
        throw std::runtime_error("compress");
    z.resize(n);
    Bytes png = {137, 80, 78, 71, 13, 10, 26, 10}, head;
    word(head, pixels);
    word(head, pixels);
    head.insert(head.end(), {8, 2, 0, 0, 0});
    chunk(png, "IHDR", head);
    chunk(png, "IDAT", z);
    chunk(png, "IEND", {});
    std::ofstream f(path, std::ios::binary);
    if (!f.write(reinterpret_cast<const char*>(png.data()), png.size()))
        throw std::runtime_error("export");
}
double noise(int i, int j, int nx, int ny, unsigned seed = 12751) {
    uint32_t h = uint32_t((i % nx + nx) % nx) * 0x7feb352dU ^
                 uint32_t((j % ny + ny) % ny) * 0x846ca68bU ^ seed;
    h = (h ^ (h >> 16)) * 0x7feb352dU;
    h = (h ^ (h >> 15)) * 0x846ca68bU;
    return double(h ^ (h >> 16)) / 4294967296.;
}
double grain(double x, double y, int nx, int ny) {
    double u = x * nx, v = y * ny;
    auto i = int(std::floor(u)), j = int(std::floor(v));
    auto ease = [](double z) { return z * z * (3. - 2. * z); };
    u = ease(u - i);
    v = ease(v - j);
    auto strip = [&](int k) { return std::lerp(noise(i, k, nx, ny), noise(i + 1, k, nx, ny), u); };
    return std::lerp(strip(j), strip(j + 1), v) - .5;
}
struct Surface {
    Colour diffuse;
    double rough, height;
};
Surface pigment(int material, int i, int j) {
    double u = double(i) / pixels, v = double(j) / pixels;
    double cloud = grain(u, v, 5, 5) + .5 * grain(u, v, 13, 13) + .25 * grain(u, v, 29, 29);
    double fine = grain(u, v, 196, 196), grit = grain(u, v, 413, 413);
    if (material == 0) {
        // Each citrus oil gland has a depressed centre and a shallow raised rim.
        int n = 67;
        double d = 4.;
        for (int a = int(u * n) - 1; a <= int(u * n) + 1; ++a)
            for (int b = int(v * n) - 1; b <= int(v * n) + 1; ++b) {
                double x = u * n - a - noise(a, b, n, n), y = v * n - b - noise(a, b, n, n, 2942);
                d = std::min(d, (x * x + y * y) * (.72 + noise(a, b, n, n, 122)));
            }
        double pit = std::exp(-d * 21), rim = std::exp(-d * 4) - pit;
        double lift = grit * 7 + fine * 17 + cloud * 12 - 30 * pit + 13 * rim;
        return {{180 + lift * .7, 159 + lift + cloud * 29, 138 + lift + cloud * 26},
                104 + fine * 31 + 52 * pit,
                1.24 * rim - .88 * pit + .41 * fine + .104 * grit};
    }
    if (material == 1) {
        double brush = grain(u, v, 6, 492), thread = grain(u, v, 41, 408),
               grainy = grain(u, v, 2, 213);
        double c = 169 + brush * 14 + thread * 9 + grit * 4 + grainy * 5 + cloud * 3;
        return {
            {c, c, c}, 108 + brush * 74 + thread * 47, .145 * brush + .052 * thread + .079 * grit};
    }
    if (material == 3) {
        // Recycled fibre flecks and the underlying flutes of thin kraft linerboard.
        double pulp = grain(u, v, 222, 77) + .35 * grain(u, v, 19, 93);
        double fleck = std::max(0., .42 * fine + .86 * pulp + grit - .655);
        double flute = std::cos(v * 6.283185307179586 * 39 + 1.5 * cloud);
        double c = 171 + 12 * cloud + 18 * pulp + 29 * grit + 9 * fine + 3 * flute - 164 * fleck;
        return {{c + 2 * pulp, c + .6 * fine, c},
                177 + 49 * grit,
                .077 * flute + .185 * grit + .164 * pulp - .32 * fleck};
    }
    if (material == 4) {
        // Satin mould finish. No baked shading so the edges take the local key light.
        double c = 192 + cloud * 3.5 + fine * 6 + grit * 11;
        return {{c, c, c},
                119 + fine * 58 + grit * 31 + cloud * 21,
                .074 * fine + .063 * grit + .029 * cloud};
    }
    double glaze = grain(u, v, 43, 43);
    double speck = std::max(0., grain(u, v, 133, 133) + .27 * glaze - .435);
    double c = 182 + cloud * 16 + glaze * 5 + fine * 4 - 705 * speck;
    return {{c, c + glaze * 4, c + cloud * 5},
            96 + glaze * 22 + 183 * speck,
            .26 * glaze + .054 * fine + cloud * .322 - speck * 1.81};
}
void make(const std::filesystem::path& root, const std::string& name, int m) {
    std::vector<Surface> map;
    for (int j = 0; j < pixels; ++j)
        for (int i = 0; i < pixels; ++i)
            map.push_back(pigment(m, i, j));
    auto tap = [&](int i, int j) -> const Surface& {
        return map[((j + pixels) % pixels) * pixels + (i + pixels) % pixels];
    };
    save(root / "textures" / (name + ".png"), [&](int i, int j) { return tap(i, j).diffuse; });
    save(root / "pbr" / (name + "_rough.png"), [&](int i, int j) {
        double x = tap(i, j).rough;
        return Colour{x, x, x};
    });
    save(root / "pbr" / (name + "_normal.png"), [&](int i, int j) {
        double a = tap(i - 1, j).height - tap(i + 1, j).height,
               b = tap(i, j + 1).height - tap(i, j - 1).height;
        double scale = 127. / std::sqrt(1 + a * a + b * b);
        return Colour{128 + a * scale, 128 + b * scale, 128 + scale};
    });
}
} // namespace
int main() {
    std::filesystem::path root = "scenes/cloud_home";
    make(root, "rind", 0);
    make(root, "brushed", 1);
    make(root, "glaze", 2);
    make(root, "kraft", 3);
    make(root, "polymer", 4);
}
