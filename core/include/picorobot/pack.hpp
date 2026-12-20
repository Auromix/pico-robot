#pragma once
#include "math.hpp"
#include <string_view>

namespace pr {
enum class Mechanism { Articulated, Cartesian };
struct Range {
    float low{}, high{};
};
struct Robot {
    std::string_view id, name, fingerprint;
    Mechanism architecture{};
    unsigned color{};
    int arms{};
    float upper{}, lower{}, tool{};
    Vec base[2]{}, home[2]{};
    Range limits[5]{};
    int dof() const { return architecture == Mechanism::Cartesian ? 3 : 5; }
};
} // namespace pr
#include "catalog.hpp"
