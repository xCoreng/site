// Position of a lift car: a coordinate on one vertical axis, decoded from an absolute position sensor.
// Teaching code. It is not a safety function and carries no safety integrity level.
#pragma once
#include <boost/circular_buffer.hpp>
#include <boost/crc.hpp>
#include <boost/units/absolute.hpp>
#include <boost/units/quantity.hpp>
#include <boost/units/systems/si.hpp>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace lift {
namespace bu = boost::units;

// x is a point on the axis, dx is a difference of two points. They are different types:
// point - point = difference, point + difference = point, point + point does not compile.
using Position = bu::quantity<bu::absolute<bu::si::length>>;
using Delta = bu::quantity<bu::si::length>;

inline Delta metres(double v) { return v * bu::si::meters; }
inline Position at(double v) { return Position::from_value(v); }

// Signed difference of two readings of a free running N bit counter (2 <= bits <= 32).
// Right only if the true movement between the two reads is inside [-2^(N-1), 2^(N-1)).
inline std::int64_t counter_delta(std::uint32_t now, std::uint32_t before, unsigned bits) {
    if (bits < 2 || bits > 32) throw std::invalid_argument("counter width");
    const std::uint64_t range = std::uint64_t{1} << bits;
    const std::uint64_t d = (std::uint64_t{now} - std::uint64_t{before}) & (range - 1);
    return d >= range / 2 ? static_cast<std::int64_t>(d) - static_cast<std::int64_t>(range)
                          : static_cast<std::int64_t>(d);
}

// The coordinate frame: which count is x = 0 and how long one count is. Up is positive.
struct Axis {
    std::int64_t origin_count;   // count read with the car sill level with the ground floor sill
    double metres_per_count;
    Axis(std::int64_t origin, double step) : origin_count(origin), metres_per_count(step) {
        if (!std::isfinite(step) || step <= 0) throw std::invalid_argument("resolution must be positive");
    }
    Position position(std::int64_t count) const {
        return at(static_cast<double>(count - origin_count) * metres_per_count);
    }
};

// ---- frame ----------------------------------------------------------------------------------------
// Our own teaching layout: 24 bit position, 6 bit life counter, nE, nW (both low active), 6 bit CRC.
// The CRC is the one of the BiSS profiles: x^6 + x + 1 (truncated 0x03), start 0, sent inverted.
inline constexpr unsigned pos_bits = 24, life_bits = 6, data_bits = pos_bits + life_bits + 2;
inline constexpr unsigned frame_bits = data_bits + 6;

inline std::uint8_t crc6(std::uint32_t data) {
    boost::crc_basic<6> crc(0x03, 0x00, 0x3F, false, false);
    for (int i = data_bits - 8; i >= 0; i -= 8)          // MSB first, eight bits at a time
        crc.process_bits(static_cast<unsigned char>(data >> i), 8);
    return static_cast<std::uint8_t>(crc.checksum());
}

struct Sample { std::uint32_t count; std::uint8_t life; bool error; bool warning; };

inline std::uint64_t encode(const Sample& s) {
    if (s.count >= (1u << pos_bits)) throw std::out_of_range("position does not fit the frame");
    const std::uint32_t data = (s.count << 8) | ((s.life & 0x3Fu) << 2) |
                               (s.error ? 0u : 2u) | (s.warning ? 0u : 1u);
    return (std::uint64_t{data} << 6) | crc6(data);
}

inline std::optional<Sample> decode(std::uint64_t frame) {   // nullopt: the CRC does not match
    if (frame >> frame_bits) return std::nullopt;
    const auto data = static_cast<std::uint32_t>(frame >> 6);
    if (crc6(data) != (frame & 0x3F)) return std::nullopt;
    return Sample{data >> 8, static_cast<std::uint8_t>((data >> 2) & 0x3F), !(data & 2u), !(data & 1u)};
}

// ---- tracker --------------------------------------------------------------------------------------
enum class Verdict { accepted, bad_crc, sensor_error, stale_counter, time_not_newer, outside_shaft, jump, lost };

inline const char* name(Verdict v) {
    static const char* n[] = {"accepted", "bad CRC", "sensor error bit", "stale life counter",
                              "time not newer", "outside the shaft", "implausible jump", "position lost"};
    return n[static_cast<int>(v)];
}

struct Limits {
    double v_max = 3.0;         // m/s, above the rated 2.5 m/s of the simulated lift
    double margin = 0.005;      // m
    double gap_cap = 0.002;     // s: elapsed time never widens the step allowance beyond this
    double max_silence = 0.05;  // s without an accepted frame before the position is declared lost
    double rest_time = 0.5;     // s the car must stay within the margin before a position is reported
    int max_refusals = 3;       // consecutive jumps, or consecutive bad timestamps, that latch "lost"
    unsigned max_life_step = 8; // the life counter must advance by 1 to this many
    double x_min = -8.0, x_max = 52.0;
};

class Tracker {
public:
    Tracker(Axis axis, Limits lim = {}) : axis_(axis), lim_(lim), recent_(8) {
        if (!(lim.v_max > 0) || !(lim.margin >= 0) || !(lim.gap_cap > 0) || !(lim.max_silence > 0) ||
            !(lim.rest_time > 0) || lim.max_refusals < 1 || lim.max_life_step < 1 || lim.max_life_step > 32 ||
            !(lim.x_min < lim.x_max) ||
            !std::isfinite(lim.v_max + lim.margin + lim.gap_cap + lim.max_silence + lim.rest_time +
                           lim.x_min + lim.x_max))
            throw std::invalid_argument("limits");
    }

    // One frame received at time t (seconds). A refused frame never changes the reported position;
    // repeated refusals or a long silence make the position unknown.
    Verdict feed(double t, std::uint64_t frame) {
        if (lost_) return Verdict::lost;
        if (!std::isfinite(t) || (!recent_.empty() && t <= recent_.back().t)) {   // frozen or stepped back
            if (++bad_times_ >= lim_.max_refusals) lost_ = true;
            return refuse(Verdict::time_not_newer);
        }
        if (!recent_.empty() && t - recent_.back().t > lim_.max_silence) { lost_ = true; return Verdict::lost; }
        const auto s = decode(frame);
        if (!s) return refuse(Verdict::bad_crc);
        if (s->error) return refuse(Verdict::sensor_error);
        if (last_life_) {
            const unsigned step = (s->life - *last_life_) & 0x3Fu;
            if (step == 0 || step > lim_.max_life_step) return refuse(Verdict::stale_counter);
        }
        const Position x = axis_.position(s->count);
        if (x.value() < lim_.x_min || x.value() > lim_.x_max) return refuse(Verdict::outside_shaft);
        if (!recent_.empty() && !(reachable(recent_.back(), t, x, lim_.gap_cap) &&
                                  reachable(recent_.front(), t, x, 1e9))) {       // last and oldest of eight
            if (++jumps_ >= lim_.max_refusals) lost_ = true;
            return refuse(Verdict::jump);
        }
        jumps_ = bad_times_ = 0;
        last_life_ = s->life;
        recent_.push_back({t, x});
        if (!confirmed_) {
            if (!anchor_ || std::abs((x - anchor_->x).value()) > lim_.margin) anchor_ = Entry{t, x};
            else confirmed_ = t - anchor_->t >= lim_.rest_time;
        }
        return Verdict::accepted;
    }

    // Call on every controller cycle, also when no frame arrived. "now" is read from the same clock as t.
    bool valid(double now) {
        if (!std::isfinite(now)) return false;
        if (!recent_.empty() && (now < recent_.back().t || now - recent_.back().t > lim_.max_silence)) lost_ = true;
        return !lost_ && confirmed_;
    }
    // The last accepted value, which may be up to max_silence old: see age().
    std::optional<Position> position(double now) {
        if (!valid(now)) return std::nullopt;
        return recent_.back().x;
    }
    std::optional<double> age(double now) {
        if (!valid(now)) return std::nullopt;
        return now - recent_.back().t;
    }
    // Deliberate act of a supervisor. A position is reported again only after the car has been at rest.
    void reacquire() {
        recent_.clear(); last_life_.reset(); anchor_.reset();
        jumps_ = bad_times_ = 0; lost_ = confirmed_ = false;
    }

private:
    struct Entry { double t; Position x; };
    bool reachable(const Entry& from, double t, Position x, double cap) const {
        const Delta step = x - from.x;                                             // point minus point
        return std::abs(step.value()) <= lim_.v_max * std::min(t - from.t, cap) + lim_.margin;
    }
    Verdict refuse(Verdict v) { anchor_.reset(); return v; }                       // rest starts again
    Axis axis_;
    Limits lim_;
    boost::circular_buffer<Entry> recent_;
    std::optional<Entry> anchor_;
    std::optional<std::uint8_t> last_life_;
    int jumps_ = 0, bad_times_ = 0;
    bool lost_ = false, confirmed_ = false;
};

// ---- landings -------------------------------------------------------------------------------------
struct Landing { std::string label; Position x; };

class Landings {
public:
    explicit Landings(std::vector<Landing> l) : l_(std::move(l)) {
        if (l_.empty()) throw std::invalid_argument("no landings");
        for (std::size_t i = 0; i < l_.size(); ++i) {
            if (!std::isfinite(l_[i].x.value())) throw std::invalid_argument("landing position");
            if (i && !((l_[i].x - l_[i - 1].x).value() > 0)) throw std::invalid_argument("landings must go up");
        }
    }
    const Landing& nearest(Position x) const {
        const Landing* best = &l_.front();
        for (const auto& f : l_)
            if (std::abs((x - f.x).value()) < std::abs((x - best->x).value())) best = &f;
        return *best;
    }
    const std::vector<Landing>& all() const { return l_; }

private:
    std::vector<Landing> l_;
};

// Simulated thresholds: stop within 10 mm, correct when the sill error passes 20 mm.
inline constexpr double stopping_accuracy = 0.010, levelling_accuracy = 0.020, door_zone = 0.200;
enum class Levelling { within, relevel, fault };

// A decision from position alone. NOT sufficient to move a car: a real controller also needs door and lock
// state, independent unlocking zone supervision, overload, a re-levelling speed limit and the target landing.
// stopping_accuracy is used only by the simulation; nothing here checks that a correction ends within it.
inline Levelling levelling(std::optional<Position> x, Position floor) {
    if (!x) return Levelling::fault;                       // never move on an unknown position
    const double e = (*x - floor).value();
    if (!std::isfinite(e) || std::abs(e) > door_zone) return Levelling::fault;
    return std::abs(e) > levelling_accuracy ? Levelling::relevel : Levelling::within;
}

// Elastic elongation of the suspension under an added load: dL = F L / (E A).
inline Delta rope_stretch(double added_kg, Delta rope_length, double e_pa = 1.0e11, double area_m2 = 2.0e-4) {
    if (!std::isfinite(added_kg) || !(rope_length.value() > 0) || !(e_pa > 0) || !(area_m2 > 0))
        throw std::invalid_argument("rope");
    return metres(added_kg * 9.80665 * rope_length.value() / (e_pa * area_m2));
}
}  // namespace lift
