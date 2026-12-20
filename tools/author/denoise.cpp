// Filter the linear Cycles light buffer before exporting the engine texture.
// Build with the OIDN 2.x headers and link against OpenImageDenoise.
#include <OpenImageDenoise/oidn.h>
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

void check(OIDNDevice device) {
    const char* error = nullptr;
    if (oidnGetDeviceError(device, &error) != OIDN_ERROR_NONE) {
        std::cerr << "OpenImageDenoise: " << (error ? error : "Unknown error") << "\n";
        std::exit(5);
    }
}
int main(int argc, char** argv) {
    if (argc != 4) {
        std::cerr << "Usage: denoise irradiance.npy filtered.npy resolution\n";
        return 2;
    }
    std::ifstream input(argv[1], std::ios::binary);
    uint32_t n = std::stoul(argv[3]);
    if (!input || n < 256 || n > 8192)
        return 2;
    std::string header;
    std::getline(input, header);
    auto dims = std::to_string(n) + ", " + std::to_string(n) + ", 4";
    if (header.find("NUMPY") == std::string::npos || header.find("<f4") == std::string::npos ||
        header.find(dims) == std::string::npos || header.find("False") == std::string::npos)
        return 3;
    std::vector<float> texels(size_t(n) * n * 4);
    if (!input.read(reinterpret_cast<char*>(texels.data()), texels.size() * 4) ||
        input.peek() != EOF)
        return 3;
    auto device = oidnNewDevice(OIDN_DEVICE_TYPE_CPU);
    if (!device)
        return 4;
    oidnSetDeviceInt(device, "numThreads", 5);
    oidnCommitDevice(device);
    check(device);
    auto filter = oidnNewFilter(device, "RTLightmap");
    check(device);
    for (const char* field : {"color", "output"}) {
        oidnSetSharedFilterImage(filter, field, texels.data(), OIDN_FORMAT_FLOAT3, n, n, 0, 16,
                                 size_t(n) * 16);
    }
    oidnSetFilterInt(filter, "maxMemoryMB", 1400);
    oidnCommitFilter(filter);
    check(device);
    oidnExecuteFilter(filter);
    check(device);
    oidnReleaseFilter(filter);
    oidnReleaseDevice(device);
    for (float x : texels)
        if (!std::isfinite(x))
            return 6;
    std::ofstream out(argv[2], std::ios::binary);
    out << header << '\n';
    if (!out.write(reinterpret_cast<const char*>(texels.data()), texels.size() * 4))
        return 7;
    std::cout << "Filtered " << n << " x " << n << " lightmap\n";
}
