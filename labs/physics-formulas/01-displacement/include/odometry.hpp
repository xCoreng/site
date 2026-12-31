// Odometry of a differential drive robot. Displacement is final position minus initial position.
#pragma once
#include <boost/geometry.hpp>
#include <boost/geometry/geometries/linestring.hpp>
#include <boost/geometry/geometries/point_xy.hpp>
#include <boost/units/base_dimension.hpp>
#include <boost/units/base_unit.hpp>
#include <boost/units/make_system.hpp>
#include <boost/units/quantity.hpp>
#include <boost/units/systems/si/length.hpp>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <stdexcept>

namespace odo {
namespace bg = boost::geometry;
namespace bu = boost::units;
using Point = bg::model::d2::point_xy<double>;
using Path = bg::model::linestring<Point>;

// Encoder ticks get their own dimension, so "metres + ticks" does not compile.
struct tick_dim : bu::base_dimension<tick_dim, 9001> {};
struct tick_base : bu::base_unit<tick_base, tick_dim::dimension_type, 9001> {};
using tick_unit = bu::unit<tick_dim::dimension_type, bu::make_system<tick_base>::type>;
using Ticks = bu::quantity<tick_unit, std::int64_t>;
using Metres = bu::quantity<bu::si::length>;
using MetresPerTick = bu::quantity<bu::divide_typeof_helper<bu::si::length, tick_unit>::type>;

inline Metres metres(double v) { return v * bu::si::meter; }
inline Ticks ticks(std::int64_t v) { return Ticks::from_value(v); }

struct Geometry {                    // what the software believes (or what is really there)
    Metres radius_left, radius_right, base;
    Ticks counts_per_rev;

    void validate() const {
        for (double v : {radius_left.value(), radius_right.value(), base.value()})
            if (!(std::isfinite(v) && v > 0)) throw std::invalid_argument("lengths must be finite and positive");
        if (counts_per_rev.value() <= 0) throw std::invalid_argument("counts per revolution must be positive");
    }
    MetresPerTick per_tick(Metres radius) const {
        return 2 * std::numbers::pi * radius / bu::quantity<tick_unit>(counts_per_rev);
    }
};

// 16-bit hardware counter: the difference is taken modulo 65536 and read as signed.
// Valid only if a wheel moves less than 32768 counts between two reads.
inline Ticks counter_delta(std::uint16_t now, std::uint16_t before) {
    return ticks(static_cast<std::int16_t>(static_cast<std::uint16_t>(now - before)));
}

enum class Method { euler, midpoint, arc };

struct Pose { double x = 0, y = 0, theta = 0; };   // metres, metres, radians

inline Pose finite(Pose p) {      // a NaN accepted once would stay in the pose for ever
    if (!std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.theta))
        throw std::invalid_argument("non finite pose");
    return p;
}

// One update of the pose from the ground travel of each wheel since the last read.
inline Pose advance(Pose p, Metres left, Metres right, Metres base, Method m) {
    const double dl = left.value(), dr = right.value(), b = base.value();
    if (!std::isfinite(dl) || !std::isfinite(dr) || !(b > 0))
        throw std::invalid_argument("non finite wheel travel or wheel base");
    const double ds = 0.5 * (dr + dl);          // travel of the axle midpoint
    const double dth = (dr - dl) / b;           // change of heading
    double chord = ds, heading = p.theta;
    if (m != Method::euler) heading += 0.5 * dth;
    if (m == Method::arc && dth != 0.0) chord = ds * std::sin(0.5 * dth) / (0.5 * dth);
    return {p.x + chord * std::cos(heading), p.y + chord * std::sin(heading), p.theta + dth};
}

class Odometer {
public:
    Odometer(Geometry g, Method m, Pose start, std::uint16_t left, std::uint16_t right)
        : g_(g), method_(m), start_(finite(start)), pose_(start), left_(left), right_(right) { g_.validate(); }

    void read(std::uint16_t left, std::uint16_t right) {
        move(bu::quantity<tick_unit>(counter_delta(left, left_)) * g_.per_tick(g_.radius_left),
             bu::quantity<tick_unit>(counter_delta(right, right_)) * g_.per_tick(g_.radius_right));
        left_ = left;
        right_ = right;
    }
    void move(Metres dl, Metres dr) {
        pose_ = advance(pose_, dl, dr, g_.base, method_);
        travelled_ += std::abs(0.5 * (dl.value() + dr.value()));
    }
    void fix(Pose measured) { pose_ = finite(measured); }    // absolute fix, for example a floor marker
    Pose pose() const { return pose_; }
    double travelled() const { return travelled_; }  // a sum of magnitudes: never decreases
    Point displacement() const {                     // a vector: final minus initial
        Point d(pose_.x, pose_.y);
        bg::subtract_point(d, Point(start_.x, start_.y));
        return d;
    }

private:
    Geometry g_;
    Method method_;
    Pose start_, pose_;
    double travelled_ = 0;
    std::uint16_t left_, right_;
};

inline double norm(const Point& p) { return bg::distance(p, Point(0, 0)); }
inline double error_m(const Pose& a, const Pose& b) { return bg::distance(Point(a.x, a.y), Point(b.x, b.y)); }

}  // namespace odo
