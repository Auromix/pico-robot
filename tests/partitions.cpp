#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <picorobot/partitions.hpp>
#include <string>

#define EXPECT(condition)                                                                          \
    do {                                                                                           \
        if (!(condition)) {                                                                        \
            std::cerr << __LINE__ << " " #condition "\n";                                          \
            return 1;                                                                              \
        }                                                                                          \
    } while (false)
using namespace pr;

namespace {
Batch screen(float left, float rightEdge, bool onX = false) {
    Batch b;
    for (Vec point :
         {Vec{left, 0, 0}, Vec{rightEdge, 0, 0}, Vec{left, 0, 3}, Vec{rightEdge, 0, 3}}) {
        if (onX) {
            point.y = -point.x;
            point.x = 0;
        }
        SurfaceVertex vertex{};
        vertex.p = point;
        b.vertices.push_back(vertex);
    }
    // Facing the negative Y half-space, or negative X around a corner.
    b.indices = {0, 1, 2, 2, 1, 3};
    return b;
}
// Independent segment/triangle check. Use the real winding and positions
// before any rectangle pairing, projection or subdivision.
struct Face {
    Vec base, u, v;
    bool frontHit(Vec eye, Vec target) const {
        Vec dir = target - eye, cross = dir.cross(v);
        float det = u.dot(cross);
        if (!(det > 1.e-7f))
            return false;
        Vec from = eye - base;
        float x = from.dot(cross);
        if (x < 0 || x > det)
            return false;
        Vec q = from.cross(u);
        float y = dir.dot(q);
        if (y < 0 || x + y > det)
            return false;
        float t = v.dot(q);
        return t > 0 && t < det;
    }
};

struct Group {
    ViewBounds bounds{{2001, 2001, 2001}, {-2001, -2001, -2001}};
    unsigned faces = 0;
    void add(const Batch& b) {
        for (const auto& v : b.vertices) {
            auto& l = bounds.lo;
            auto& h = bounds.hi;
            l = {std::min(l.x, v.p.x), std::min(l.y, v.p.y), std::min(l.z, v.p.z)};
            h = {std::max(h.x, v.p.x), std::max(h.y, v.p.y), std::max(h.z, v.p.z)};
        }
        faces += unsigned(b.indices.size() / 3);
    }
};
} // namespace

int main(int argc, char** argv) {
    Partitions p;
    const ViewBounds prop{{-.12f, 1, .25f}, {.12f, 1.3f, .85f}};
    const Vec eye{0, -1, 1.45f};
    Environment e;
    e.batches = {screen(-1, 1)};
    auto& panel = e.batches.front().indices;
    panel.insert(panel.begin() + 3, {0, 0, 1});
    p.build(e);
    EXPECT(p.count() == 1 && !p.hides(prop));
    EXPECT(p.update(eye) && p.hides(prop));
    EXPECT(!p.update(eye + right * .03f) && p.hides(prop));
    EXPECT(p.update(eye + right * .04f) && p.hides(prop));
    EXPECT(!p.hides({prop.hi, prop.lo}));
    EXPECT(!p.hides({{-1, -.2f, .4f}, {.4f, 1, 1.2f}}));
    EXPECT(!p.hides({{-.2f, 1, 4.9f}, {.2f, 2, 5.2f}}));
    EXPECT(!p.hides({{-.1f, 1, -2.3f}, {.1f, 2, -2}}));
    EXPECT(p.update({0, -.22f, 1}) && !p.hides(prop));
    EXPECT(p.update({0, 2, 1}) && !p.hides({{-.1f, -1, 1}, {.1f, -.9f, 2}}));
    EXPECT(p.update({0, std::numeric_limits<float>::quiet_NaN(), 1}) && !p.hides(prop));

    // A narrow opening cannot be closed by taking just the outside silhouette.
    e.batches = {screen(-2, -.04f), screen(.04f, 2)};
    p.build(e);
    p.update(eye);
    EXPECT(!p.hides({{-1, 1, 0}, {1, 1.3f, 2}}));
    EXPECT(p.hides({{.9f, 1, 0}, {1, 1.3f, 2}}));
    // A ray from the centre is blocked, a ray from the other eye clears the edge.
    e.batches = {screen(-1, .012f)};
    p.build(e);
    p.update(eye);
    EXPECT(!p.hides({{0, 1, 1}, {.001f, 1.1f, 1.1f}}));
    e.batches = {screen(-1, 1, true)};
    p.build(e);
    p.update({-1, 0, 1});
    EXPECT(p.hides({{1, 0, 1}, {2, .2f, 2}}));

    // A nonopaque surface, an articulated door, malformed pairs, a split
    // across the wrong diagonal and a sloping triangle can never form a wall.
    e.batches.assign(7, screen(-1, 1));
    e.batches[0].kind = 2;
    e.batches[1].item = 0;
    e.batches[2].indices = {0, 1, 2};
    e.batches[3].indices = {0, 1, 2, 0, 1, 3};
    e.batches[4].indices = {0, 1, 2, 0, 1, 2};
    e.batches[5].vertices[0].p.y = .0001f;
    e.batches[6].indices = {0, 1, 2, 2, 3, 1};
    p.build(e);
    p.update(eye);
    EXPECT(p.count() == 0 && !p.hides(prop));

    const auto* match = std::find_if(std::begin(worlds), std::end(worlds),
                                     [](const auto& w) { return w.id == "cloud_home"; });
    EXPECT(match != std::end(worlds));
    const auto& home = *match;
    std::ifstream stream("scenes/" + std::string(home.id) + "/model.prscene", std::ios::binary);
    std::vector<uint8_t> input{std::istreambuf_iterator<char>(stream), {}};
    EXPECT(e.read(home, input.data(), input.size()));
    p.build(e);
    std::map<uint32_t, Group> rooms;
    std::vector<Face> faces;
    std::vector<Group> sections;
    for (const auto& batch : e.batches) {
        if (batch.item >= 0)
            continue;
        rooms[batch.zone].add(batch);
        sections.emplace_back().add(batch);
        if (batch.kind != 0)
            continue;
        for (size_t j = 0; j < batch.indices.size(); j += 3) {
            const auto vertex = [&](int k) { return batch.vertices[batch.indices[j + k]].p; };
            Vec a = vertex(0), b = vertex(1), c = vertex(2);
            if (std::max({a.z, b.z, c.z}) - std::min({a.z, b.z, c.z}) >= 2.f)
                faces.push_back({a, b - a, c - a});
        }
    }
    EXPECT(p.count() >= 20);
    std::cout << "Opaque rectangles " << p.count() << " zones " << rooms.size() << '\n';
    Vec padding{Partitions::radius, Partitions::radius, Partitions::radius};
    unsigned total = 0, samples = 0;
    // Optionally check the actual camera positions supplied by a renderer.
    // No dependency on a particular engine or its camera file format.
    struct View {
        std::string id;
        Vec eye;
    };
    std::vector<View> stops;
    if (argc == 1) {
        for (int i = 0; i < home.stops; ++i) {
            const auto& stop = home.areas[i];
            stops.push_back({std::string(stop.id), stop.eye});
        }
    } else {
        EXPECT(argc == 2 && std::string_view(argv[1]) == "--views");
        View v;
        while (std::cin >> v.id) {
            EXPECT(std::cin >> v.eye.x >> v.eye.y >> v.eye.z);
            EXPECT(v.eye.valid());
            stops.push_back(v);
        }
        EXPECT(std::cin.eof() && !stops.empty());
    }
    for (const auto& stop : stops) {
        p.update(stop.eye);
        unsigned hidden = 0;
        for (const auto& entry : rooms)
            if (p.hides(entry.second.bounds))
                hidden += entry.second.faces;
        unsigned skipped = 0;
        for (const auto& part : sections) {
            auto box = part.bounds;
            if (!p.hides(box))
                continue;
            skipped += part.faces;
            for (int n = 0; n < 9; ++n) {
                Vec from = stop.eye;
                if (n < 8)
                    from += {n & 1 ? padding.x : -padding.x, n & 2 ? padding.y : -padding.y,
                             n & 4 ? padding.z : -padding.z};
                for (int k = 0; k < 27; ++k) {
                    const auto at = [&](int i, float a, float b) {
                        return a + (b - a) * float(i % 3) * .5f;
                    };
                    Vec to{at(k, box.lo.x, box.hi.x), at(k / 3, box.lo.y, box.hi.y),
                           at(k / 9, box.lo.z, box.hi.z)};
                    EXPECT(std::any_of(faces.begin(), faces.end(),
                                       [&](const Face& f) { return f.frontHit(from, to); }));
                    ++samples;
                }
            }
        }
        std::cout << stop.id << " hidden by zone " << hidden << " by section " << skipped << '\n';
        EXPECT(hidden < e.triangles);
        total += hidden;
    }
    std::cout << "Checked " << samples << " obstructed lines of sight\n";
    if (argc == 1)
        EXPECT(total > e.triangles && samples > 10000);
}
