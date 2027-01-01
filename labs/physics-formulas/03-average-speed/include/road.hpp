// A simulated carriageway (straights and circular arcs) measured with Boost.Geometry.
#pragma once
#include <boost/geometry.hpp>
#include <boost/geometry/geometries/linestring.hpp>
#include <boost/geometry/geometries/point_xy.hpp>
#include <cmath>
#include <vector>

namespace road {
namespace bg = boost::geometry;
using Point = bg::model::d2::point_xy<double>;
using Line = bg::model::linestring<Point>;

struct Piece { double length; double turn_deg; };   // turn 0: straight; positive: to the left

inline const std::vector<Piece>& pieces() {
    static const std::vector<Piece> p = {
        {2000, 0}, {0, 60}, {2500, 0}, {0, -45}, {1800, 0}, {0, 90}, {1500, 0}, {0, -30}, {900, 0}};
    return p;
}
inline constexpr double curve_radius = 600.0;   // m, at the centre line of the carriageway

// offset > 0 moves to the left of the centre line. inside_of_curves ignores the sign of offset and
// always takes the inner side, crossing over on the straight before each curve.
inline Line trace(double offset, bool inside_of_curves = false) {
    constexpr double pi = 3.14159265358979323846;
    Line line;
    double x = 0, y = 0, heading = 0;
    const auto& all = pieces();
    const auto side = [&](std::size_t i) {          // lateral offset wanted on the piece or the next curve
        if (!inside_of_curves) return offset;
        for (std::size_t k = i; k < all.size(); ++k)
            if (all[k].turn_deg != 0) return all[k].turn_deg > 0 ? std::abs(offset) : -std::abs(offset);
        return 0.0;
    };
    double lateral = side(0);
    const auto put = [&](double off) { line.push_back(Point(x - off * std::sin(heading), y + off * std::cos(heading))); };
    put(lateral);
    for (std::size_t i = 0; i < all.size(); ++i) {
        const auto& p = all[i];
        if (p.turn_deg == 0) {
            const double target = i + 1 < all.size() ? side(i + 1) : lateral;
            x += p.length * std::cos(heading);
            y += p.length * std::sin(heading);
            lateral = target;
            put(lateral);
        } else {
            const double turn = p.turn_deg * pi / 180.0, sign = turn > 0 ? 1.0 : -1.0;
            const int steps = 2000;
            const double cx = x - sign * curve_radius * std::sin(heading);
            const double cy = y + sign * curve_radius * std::cos(heading);
            for (int k = 1; k <= steps; ++k) {
                heading += turn / steps;
                x = cx + sign * curve_radius * std::sin(heading);
                y = cy - sign * curve_radius * std::cos(heading);
                put(lateral);
            }
        }
    }
    return line;
}
inline double length(const Line& l) { return bg::length(l); }
inline double chord(const Line& l) { return bg::distance(l.front(), l.back()); }
}  // namespace road
