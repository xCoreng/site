// Acceleration a = (v - u) / t from vehicle speed samples, and a live harsh braking detector.
#pragma once
#include <boost/circular_buffer.hpp>
#include <boost/math/statistics/linear_regression.hpp>
#include <boost/units/quantity.hpp>
#include <boost/units/systems/si/acceleration.hpp>
#include <boost/units/systems/si/time.hpp>
#include <boost/units/systems/si/velocity.hpp>
#include <cmath>
#include <optional>
#include <stdexcept>
#include <vector>

namespace acc {
namespace bu = boost::units;
using Speed = bu::quantity<bu::si::velocity>;          // m/s
using Duration = bu::quantity<bu::si::time>;           // s
using Accel = bu::quantity<bu::si::acceleration>;      // m/s^2

inline Speed mps(double v) { return v * bu::si::meter_per_second; }
inline Speed kmh(double v) { return mps(v / 3.6); }
inline Duration seconds(double t) { return t * bu::si::second; }

// The formula of the article. The result type is checked at compile time.
inline Accel average_acceleration(Speed u, Speed v, Duration t) {
    if (!(t.value() > 0)) throw std::domain_error("the time interval must be positive");
    return (v - u) / t;
}

struct Sample {
    double t;   // seconds, time at which the speed was measured
    double v;   // m/s
};

enum class Method { endpoints, least_squares };

// Acceleration over the last `window` seconds of a stream, using only past samples.
class Estimator {
public:
    Estimator(Method method, double window, double max_gap, std::size_t capacity = 1024)
        : method_(method), window_(window), max_gap_(max_gap), buf_(capacity) {
        if (!(window > 0) || !(max_gap > 0)) throw std::invalid_argument("window and gap must be positive");
    }

    // Returns nothing until the buffer covers the window, and after a gap until it covers it again.
    std::optional<Accel> push(const Sample& s) {
        if (!std::isfinite(s.t) || !std::isfinite(s.v) || s.v < 0) { ++rejected_; return std::nullopt; }
        if (!buf_.empty()) {
            if (s.t <= buf_.back().t) { ++rejected_; return std::nullopt; }   // late or duplicated
            if (s.t - buf_.back().t > max_gap_) buf_.clear();                 // never bridge a hole
        }
        buf_.push_back(s);
        const double eps = 1e-6;
        // keep the newest sample that is at least `window` old: it is the "u" of the formula
        while (buf_.size() > 2 && s.t - buf_[1].t >= window_ - eps) buf_.pop_front();
        const Sample& first = buf_.front();
        if (buf_.size() < 2 || s.t - first.t < window_ - eps) return std::nullopt;
        if (method_ == Method::endpoints)
            return average_acceleration(mps(first.v), mps(s.v), seconds(s.t - first.t));
        ts_.clear(); vs_.clear();
        for (const Sample& p : buf_) { ts_.push_back(p.t - first.t); vs_.push_back(p.v); }
        const auto [intercept, slope] = boost::math::statistics::simple_ordinary_least_squares(ts_, vs_);
        (void)intercept;
        return slope * bu::si::meter_per_second_squared;
    }
    std::size_t rejected() const { return rejected_; }

private:
    Method method_;
    double window_, max_gap_;
    boost::circular_buffer<Sample> buf_;
    std::vector<double> ts_, vs_;
    std::size_t rejected_ = 0;
};

struct Event {
    double start, end;   // first and last time the condition held
    double peak;         // strongest deceleration seen, m/s^2, positive
};

// Opens an event when deceleration reaches `on`, closes it when it falls below `off` (hysteresis),
// and merges events separated by less than `merge` seconds.
class BrakingDetector {
public:
    BrakingDetector(double on, double off, double merge) : on_(on), off_(off), merge_(merge) {
        if (!(on > 0) || off > on || merge < 0) throw std::invalid_argument("bad thresholds");
    }
    void push(double t, Accel a) {
        const double d = -a.value();
        if (active_) {
            if (d < off_) { active_ = false; return; }
            events_.back().end = t;
            events_.back().peak = std::max(events_.back().peak, d);
        } else if (d >= on_) {
            active_ = true;
            if (!events_.empty() && t - events_.back().end < merge_) {
                events_.back().end = t;
                events_.back().peak = std::max(events_.back().peak, d);
            } else {
                events_.push_back({t, t, d});
            }
        }
    }
    void reset() { active_ = false; }   // call after a data gap
    const std::vector<Event>& events() const { return events_; }

private:
    double on_, off_, merge_;
    bool active_ = false;
    std::vector<Event> events_;
};
}  // namespace acc
