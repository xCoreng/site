// The simulated traffic, clocks and plate reader. Every error size here is a teaching value.
#pragma once
#include "average_speed.hpp"
#include <algorithm>
#include <cstdio>
#include <random>
#include <string>
#include <unordered_map>
#include <vector>

namespace sim {
using namespace avs;

inline const pt::ptime day_start(boost::gregorian::date(2027, 1, 1), pt::hours(9));

inline pt::ptime stamp(double seconds_after_start) {    // truncated to 1 ms, as the gantry records it
    return day_start + pt::milliseconds(static_cast<long long>(std::floor(seconds_after_start * 1000.0)));
}

struct Vehicle {
    std::string plate;
    double enter, travel;      // true times, s
    double path;               // m actually driven
    double average() const { return path / travel; }
};

inline std::string plate(std::mt19937& rng) {           // Mercosur pattern LLLNLNN
    std::uniform_int_distribution<int> L(0, 25), N(0, 9);
    std::string p;
    for (char c : std::string("LLLNLNN")) p += c == 'L' ? static_cast<char>('A' + L(rng)) : static_cast<char>('0' + N(rng));
    return p;
}

struct Traffic { double shortest, longest; };           // range of paths drivers take, m

inline std::vector<Vehicle> traffic(unsigned seed, int n, Traffic road) {
    std::mt19937 rng(seed);
    std::normal_distribution<double> kmh_(96.0, 11.0);
    std::uniform_real_distribution<double> path(road.shortest, road.longest), gap(0.0, 4.0);
    std::vector<Vehicle> v;
    double t = 0;
    for (int i = 0; i < n; ++i) {
        t += gap(rng);
        const double s = std::clamp(kmh_(rng), 55.0, 160.0) / 3.6, d = path(rng);
        v.push_back({plate(rng), t, d / s, d});
    }
    return v;
}
}  // namespace sim
