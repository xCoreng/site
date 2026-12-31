// The simulated building, lift and faults. Every number here is a teaching value.
#pragma once
#include "position.hpp"
#include <random>

namespace sim {
using namespace lift;

inline constexpr double tape_step = 0.0005;          // m per count of the car side tape reader
inline constexpr std::int64_t origin = 40000;        // count at the ground floor sill
inline constexpr double sheave_step = 3.14159265358979323846 * 0.400 / 4096;   // m per motor encoder count
inline constexpr double machine_x = 56.0;            // rope leaves the sheave at this coordinate, 1:1 roping
inline const Axis tape{origin, tape_step};

inline Landings building() {                         // uneven floor heights, ground floor is x = 0
    std::vector<Landing> v{{"B2", at(-6.8)}, {"B1", at(-3.6)}, {"G", at(0.0)}, {"M", at(4.5)}};
    double x = 7.9;
    for (int f = 1; f <= 13; ++f, x += 3.2) v.push_back({std::to_string(f), at(x)});
    return Landings(v);
}
inline std::uint32_t count_at(Position x) {
    return static_cast<std::uint32_t>(origin + std::llround((x - at(0)).value() / tape_step));
}
inline Delta rope_length(Position x) { return at(machine_x) - x; }
}  // namespace sim
