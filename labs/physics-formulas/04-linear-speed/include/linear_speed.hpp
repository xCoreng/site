// Linear speed v = dS/dT of a ship's position over a window, from timestamped geographic fixes.
#pragma once
#include <boost/geometry.hpp>
#include <boost/geometry/geometries/point.hpp>
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <optional>
#include <span>
#include <stdexcept>
#include <vector>

namespace ls {
namespace bg = boost::geometry;
using GeoPoint = bg::model::point<double, 2, bg::cs::geographic<bg::degree>>;  // longitude, latitude

struct Metres  { double v; };
struct Seconds { double v; };
struct Speed   { double mps; double knots() const { return mps * 3600.0 / 1852.0; } };
inline Speed operator/(Metres s, Seconds t) {
    if (!(t.v > 0)) throw std::domain_error("the time window must be positive");
    return Speed{s.v / t.v};
}
inline Speed from_knots(double kn) { return Speed{kn * 1852.0 / 3600.0}; }

struct Fix {
    double t;          // seconds from midnight, as stamped by the receiving station
    double lon, lat;   // degrees, WGS 84
    float sog;         // speed over ground reported by the ship, knots; NaN if not available
    float cog;         // course over ground, degrees; NaN if not available
};

// Geodesic distance on the WGS 84 ellipsoid (Andoyer-Lambert: first order in the flattening).
inline Metres distance(const Fix& a, const Fix& b) {
    static const bg::strategy::distance::andoyer<bg::srs::spheroid<double>> on_wgs84;
    return Metres{bg::distance(GeoPoint(a.lon, a.lat), GeoPoint(b.lon, b.lat), on_wgs84)};
}
inline bool valid_position(double lat, double lon) {
    return std::isfinite(lat) && std::isfinite(lon) && std::abs(lat) <= 90 && std::abs(lon) <= 180;
}

// Two points, straight line between them: dS is the chord.
inline Speed chord_speed(std::span<const Fix> w) {
    return distance(w.front(), w.back()) / Seconds{w.back().t - w.front().t};
}
// Every reported point: dS is the length of the polyline.
inline Speed path_speed(std::span<const Fix> w) {
    double s = 0;
    for (std::size_t i = 1; i < w.size(); ++i) s += distance(w[i - 1], w[i]).v;
    return Metres{s} / Seconds{w.back().t - w.front().t};
}
// Least squares: east(t) and north(t) fitted by straight lines; speed is the norm of the two slopes.
inline Speed fitted_speed(std::span<const Fix> w) {
    if (w.size() < 2) throw std::domain_error("a slope needs two fixes");
    constexpr double deg = 3.14159265358979323846 / 180.0;
    constexpr double a = 6378137.0, e2 = 6.69437999014e-3;   // WGS 84
    const double phi = w[w.size() / 2].lat * deg, s2 = std::sin(phi) * std::sin(phi);
    const double meridian = a * (1 - e2) / std::pow(1 - e2 * s2, 1.5);
    const double parallel = a / std::sqrt(1 - e2 * s2) * std::cos(phi);
    double mt = 0, mx = 0, my = 0;
    for (const auto& f : w) { mt += f.t; mx += f.lon - w[0].lon; my += f.lat - w[0].lat; }
    const double n = static_cast<double>(w.size());
    mt /= n; mx /= n; my /= n;
    double stt = 0, stx = 0, sty = 0;
    for (const auto& f : w) {
        const double dt = f.t - mt;
        stt += dt * dt;
        stx += dt * (f.lon - w[0].lon - mx);
        sty += dt * (f.lat - w[0].lat - my);
    }
    if (!(stt > 0)) throw std::domain_error("all fixes carry the same time");
    return Speed{std::hypot(stx / stt * deg * parallel, sty / stt * deg * meridian)};
}
// Time average of the reported speed over ground (trapezium rule).
inline std::optional<Speed> mean_reported(std::span<const Fix> w) {
    double area = 0;
    for (std::size_t i = 1; i < w.size(); ++i) {
        if (std::isnan(w[i].sog) || std::isnan(w[i - 1].sog)) return std::nullopt;
        area += 0.5 * (w[i].sog + w[i - 1].sog) * (w[i].t - w[i - 1].t);
    }
    return from_knots(area / (w.back().t - w.front().t));
}
// A linear speed of a point of a turning hull adds the rotation term v = omega * r to that of another point.
inline Speed rotation_speed(double turn_deg_per_min, Metres lever) {
    constexpr double pi = 3.14159265358979323846;
    return Speed{std::abs(turn_deg_per_min) * pi / 180.0 / 60.0 * lever.v};
}
}  // namespace ls
