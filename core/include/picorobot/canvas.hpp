#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <string_view>
#include <vector>
namespace pr::ui {
struct Rect {
    bool operator==(const Rect&) const = default;
    int x = 0, y = 0, w = 0, h = 0;
    bool hit(int px, int py) const { return px >= x && py >= y && px < x + w && py < y + h; }
    Rect pad(int dx, int dy) const { return {x + dx, y + dy, w - 2 * dx, h - 2 * dy}; }
    int cx() const { return x + w / 2; }
    int cy() const { return y + h / 2; }
};
struct Glyph {
    uint32_t code;
    int16_t left, top;
    uint16_t w, h;
    uint32_t advance;
};
static_assert(sizeof(Glyph) == 16);
class Font {
    std::vector<Glyph> glyphs;
    std::vector<size_t> offset;
    std::vector<uint8_t> bitmap;
    unsigned size = 1;
    size_t lookup(unsigned c) const {
        auto it = std::lower_bound(glyphs.begin(), glyphs.end(), c,
                                   [](const Glyph& g, unsigned k) { return g.code < k; });
        return it == glyphs.end() || it->code != c ? size_t('?' - 32) : size_t(it - glyphs.begin());
    }

  public:
    bool read(const uint8_t* data, size_t bytes) {
        if (!data || bytes < 12 || bytes > 24000000 || std::memcmp(data, "PRF1", 4))
            return false;
        uint32_t count = 0, em = 0;
        std::memcpy(&em, data + 4, 4);
        std::memcpy(&count, data + 8, 4);
        if (count < 95 || count > 25000 || em < 12 || em > 128)
            return false;
        Font next;
        next.size = em;
        size_t pos = 12;
        for (uint32_t i = 0; i < count; ++i) {
            if (pos + 16 > bytes)
                return false;
            Glyph g{};
            std::memcpy(&g, data + pos, sizeof g);
            pos += 16;
            if ((i < 95 && g.code != i + 32) || (i > 0 && g.code <= next.glyphs.back().code) ||
                g.w > em * 3 || g.h > em * 3 || g.advance > em * 192)
                return false;
            size_t n = size_t(g.w) * g.h;
            if (pos + n > bytes)
                return false;
            next.glyphs.push_back(g);
            next.offset.push_back(next.bitmap.size());
            next.bitmap.insert(next.bitmap.end(), data + pos, data + pos + n);
            pos += n;
        }
        if (pos != bytes)
            return false;
        *this = std::move(next);
        return true;
    }
    bool has(unsigned code) const { return !glyphs.empty() && glyphs[lookup(code)].code == code; }
    template <class Op> void each(std::string_view s, Op op) const {
        if (glyphs.empty())
            return;
        for (size_t i = 0; i < s.size();) {
            unsigned c = uint8_t(s[i++]);
            int n = c < 128 ? 0 : c >= 240 ? 3 : c >= 224 ? 2 : 1;
            if (n)
                c &= 127u >> (n + 1);
            while (n-- && i < s.size())
                c = (c << 6) | (s[i++] & 63);
            size_t index = lookup(c);
            op(glyphs[index], bitmap.data() + offset[index]);
        }
    }
    float ratio(float height) const { return height / float(size); }
    float width(std::string_view text, float height) const {
        float x = 0;
        each(text, [&](const Glyph& g, const uint8_t*) { x += g.advance; });
        return x * ratio(height) / 64;
    }
};
struct Canvas {
    int width = 0, height = 0;
    std::vector<uint32_t> pixels;
    Font font;
    int missing = 0;
    void begin(int w, int h) {
        width = w;
        height = h;
        pixels.assign(size_t(width) * height, 0);
        missing = 0;
    }
    static uint32_t rgba(uint32_t rgb) {
        return ((rgb & 255) << 16) | (rgb & 0xff00) | ((rgb >> 16) & 255) | 0xff000000u;
    }
    void dot(int x, int y, uint32_t color, float alpha = 1) {
        if (unsigned(x) >= unsigned(width) || unsigned(y) >= unsigned(height) || alpha <= 0)
            return;
        auto& pixel = pixels[size_t(y) * width + x];
        auto src = rgba(color);
        if (alpha >= .998f) {
            pixel = src;
            return;
        }
        unsigned a = unsigned(alpha * 255);
        if (!pixel) {
            pixel = (src & 0xffffffu) | (a << 24);
            return;
        }
        unsigned inv = 256 - a;
        uint32_t rb = ((pixel & 0xff00ff) * inv + (src & 0xff00ff) * a) >> 8;
        uint32_t g = ((pixel & 0xff00) * inv + (src & 0xff00) * a) >> 8;
        pixel = (rb & 0xff00ff) | (g & 0xff00) | 0xff000000u;
    }
    void box(Rect r, int radius, uint32_t rgb) {
        radius = std::min({radius, r.w / 2, r.h / 2});
        auto fill = rgba(rgb);
        for (int y = std::max(r.y, 0); y < std::min(r.y + r.h, height); ++y) {
            float d = std::max(0.f, radius - .5f - std::min(y - r.y, r.y + r.h - 1 - y));
            float inset =
                d > 0 ? radius - std::sqrt(std::max(0.f, radius * float(radius) - d * d)) : 0;
            int k = int(std::ceil(inset));
            auto start = pixels.begin() + y * width;
            int a = std::clamp(r.x + k, 0, width), b = std::clamp(r.x + r.w - k, 0, width);
            if (b > a)
                std::fill(start + a, start + b, fill);
            if (k > 0) {
                dot(r.x + k - 1, y, rgb, k - inset);
                dot(r.x + r.w - k, y, rgb, k - inset);
            }
        }
    }
    void circle(int x, int y, int r, uint32_t color) {
        box({x - r, y - r, 2 * r, 2 * r}, r, color);
    }
    void stroke(int x, int y, int a, int b, int w, uint32_t color) {
        int n = std::max(std::abs(x - a), std::abs(y - b));
        if (!n) {
            circle(x, y, w / 2, color);
            return;
        }
        for (int i = 0; i <= n; ++i)
            circle(x + (a - x) * i / n, y + (b - y) * i / n, w / 2, color);
    }
    void text(Rect r, std::string_view value, float size, uint32_t ink, int align = 0) {
        if (value.empty() || r.w < 1 || r.h < 1)
            return;
        float length = font.width(value, size);
        if (length > r.w) {
            size *= r.w / length;
            length = float(r.w);
        }
        float scale = font.ratio(size);
        float pen = r.x + (align < 0 ? 0 : align > 0 ? (r.w - length) : .5f * (r.w - length));
        float baseline = r.cy() + .365f * size;
        for (size_t i = 0; i < value.size();) {
            unsigned c = uint8_t(value[i++]);
            int n = c < 128 ? 0 : c >= 240 ? 3 : c >= 224 ? 2 : 1;
            if (n)
                c &= 127u >> (n + 1);
            while (n-- && i < value.size())
                c = (c << 6) | (value[i++] & 63);
            if (!font.has(c))
                ++missing;
        }
        font.each(value, [&](const Glyph& g, const uint8_t* data) {
            float ox = pen + g.left * scale, oy = baseline + g.top * scale;
            pen += scale * g.advance / 64;
            if (!g.w || !g.h)
                return;
            auto coverage = [&](int i, int j) {
                return unsigned(i) < g.w && unsigned(j) < g.h ? float(data[j * g.w + i]) : 0.f;
            };
            for (int y = int(std::floor(oy)); y < oy + g.h * scale; ++y) {
                float v = (y + .5f - oy) / scale - .5f;
                int j = int(std::floor(v));
                v -= j;
                for (int x = int(std::floor(ox)); x < ox + g.w * scale; ++x) {
                    float u = (x + .5f - ox) / scale - .5f;
                    int i = int(std::floor(u));
                    u -= i;
                    float mask = (1 - v) * ((1 - u) * coverage(i, j) + u * coverage(i + 1, j)) +
                                 v * ((1 - u) * coverage(i, j + 1) + u * coverage(i + 1, j + 1));
                    if (mask > .5f)
                        dot(x, y, ink, mask / 255);
                }
            }
        });
    }
};
} // namespace pr::ui
