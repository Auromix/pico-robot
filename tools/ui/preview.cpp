// Offscreen preview uses the same rasterizer and layout as both Unreal targets.
#include <filesystem>
#include <fstream>
#include <iostream>
#include <picorobot/dashboard.hpp>
#include <zlib.h>

namespace {
using Bytes = std::vector<uint8_t>;
void word(Bytes& bytes, uint32_t v) {
    for (int i = 24; i >= 0; i -= 8)
        bytes.push_back(uint8_t(v >> i));
}
void chunk(Bytes& out, const char* type, const Bytes& values) {
    word(out, uint32_t(values.size()));
    size_t pos = out.size();
    out.insert(out.end(), type, type + 4);
    out.insert(out.end(), values.begin(), values.end());
    word(out, crc32(0, out.data() + pos, uInt(out.size() - pos)));
}
void png(const pr::ui::Canvas& c, const std::filesystem::path& path) {
    Bytes raw, header;
    for (int y = 0; y < c.height; ++y) {
        raw.push_back(0);
        auto* p = reinterpret_cast<const uint8_t*>(c.pixels.data() + y * c.width);
        raw.insert(raw.end(), p, p + 4 * c.width);
    }
    uLong n = compressBound(raw.size());
    Bytes encoded(n);
    if (compress2(encoded.data(), &n, raw.data(), raw.size(), 4) != Z_OK)
        std::exit(1);
    encoded.resize(n);
    Bytes data = {137, 80, 78, 71, 13, 10, 26, 10};
    word(header, c.width);
    word(header, c.height);
    header.insert(header.end(), {8, 6, 0, 0, 0});
    chunk(data, "IHDR", header);
    chunk(data, "IDAT", encoded);
    chunk(data, "IEND", {});
    std::ofstream file(path, std::ios::binary);
    if (!file.write((const char*)data.data(), data.size()))
        std::exit(1);
}
} // namespace
int main(int argc, char** argv) {
    using namespace pr;
    if (argc != 2)
        return 2;
    std::filesystem::path folder = argv[1];
    std::filesystem::create_directories(folder);
    ui::Canvas surface;
    std::ifstream source("assets/interface.prfont", std::ios::binary);
    Bytes bytes((std::istreambuf_iterator<char>(source)), {});
    if (!surface.font.read(bytes.data(), bytes.size()))
        return 3;
    Workcell c;
    Menu m;
    c.layouts[0] = initial(c.world());
    c.requested = home(c.robot());
    initialise(c.state, c.robot(), c.world(), c.saved());
    std::string names[] = {"dock",   "places",  "scenes",  "assets", "edit",     "transfer",
                           "robots", "control", "physics", "input",  "fixtures", "help"};
    for (bool english : {false, true}) {
        c.english = english;
        c.host = false;
        c.link.stop();
        for (int i = 0; i < int(Page::Hidden); ++i) {
            m.show(Page(i));
            if (m.editing()) {
                c.editor.open(c.saved());
                c.editor.pick(c.world(), 0);
            } else
                c.editor.close();
            auto sheet = dashboard(c, m);
            sheet.paint(surface);
            if (surface.missing) {
                std::cerr << names[i] << " missing " << surface.missing << std::endl;
                return 4;
            }
            png(surface, folder / (names[i] + (english ? "-en" : "") + ".png"));
        }
        c.host = true;
        c.link.stop(Connection::Phase::Lost);
        c.link.expiredAfter = .263;
        for (Page view : {Page::Dock, Page::Simulation}) {
            m.show(view);
            dashboard(c, m).paint(surface);
            if (surface.missing)
                return 4;
            std::string id = view == Page::Dock ? "timeout" : "host";
            png(surface, folder / (id + (english ? "-en" : "") + ".png"));
        }
    }
}
