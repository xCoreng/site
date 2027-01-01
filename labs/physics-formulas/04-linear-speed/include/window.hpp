// Selecting the fixes of a window, offline (centred) and online (trailing, fixed memory).
#pragma once
#include "linear_speed.hpp"
#include <boost/circular_buffer.hpp>

namespace ls {
inline constexpr double max_gap_s = 60.0;   // no window may hide a silence longer than this
// With a report every 10 s, a window of 30 s centred on a report holds 20 s of track: 60 percent must be enough,
// or only the irregular reporters would pass.
inline constexpr double min_cover = 0.6;
// A fix that would need more than this from the previous kept fix is treated as an error, not as motion.
inline constexpr double max_plausible_knots = 60.0;

// The fixes inside [centre - width/2, centre + width/2] of the fix at index k.
// Refused when the fixes cover less than 60 percent of the width or hide a long gap.
inline std::optional<std::span<const Fix>> centred(std::span<const Fix> t, std::size_t k, Seconds width) {
    const double lo = t[k].t - width.v / 2, hi = t[k].t + width.v / 2;
    std::size_t a = k, b = k;
    while (a > 0 && t[a - 1].t >= lo) { if (t[a].t - t[a - 1].t > max_gap_s) return std::nullopt; --a; }
    while (b + 1 < t.size() && t[b + 1].t <= hi) { if (t[b + 1].t - t[b].t > max_gap_s) return std::nullopt; ++b; }
    if (b == a || t[b].t - t[a].t < min_cover * width.v) return std::nullopt;
    return t.subspan(a, b - a + 1);
}

// The fixes of the `width` seconds that end at index k, with the same refusals.
inline std::optional<std::span<const Fix>> trailing_window(std::span<const Fix> t, std::size_t k, Seconds width) {
    std::size_t a = k;
    while (a > 0 && t[a - 1].t >= t[k].t - width.v) { if (t[a].t - t[a - 1].t > max_gap_s) return std::nullopt; --a; }
    if (a == k || t[k].t - t[a].t < min_cover * width.v) return std::nullopt;
    return t.subspan(a, k - a + 1);
}

// A speed never travels without the window that produced it.
struct Reading { Speed speed; Seconds window; };

// What a live monitor can do: it only has the past. It applies the same jump rule as the offline cleaning, so it can
// be fed a raw stream: every pair of neighbours in its buffer is at most 60 knots apart, hence so is every answer.
class TrailingMonitor {
public:
    explicit TrailingMonitor(Seconds width, std::size_t capacity = 512) : width_(width.v), buf_(capacity) {}
    std::optional<Reading> push(const Fix& f) {
        if (!buf_.empty() && f.t <= buf_.back().t) return std::nullopt;          // late or repeated
        if (!buf_.empty() && (distance(buf_.back(), f) / Seconds{f.t - buf_.back().t}).knots() > max_plausible_knots) {
            if (++rejected_ < 5) return std::nullopt;                            // impossible jump
            buf_.clear();                                                        // five in a row: a new track
        }
        rejected_ = 0;
        if (!buf_.empty() && f.t - buf_.back().t > max_gap_s) buf_.clear();     // silence: start again
        buf_.push_back(f);
        while (buf_.size() > 2 && f.t - buf_[1].t >= width_) buf_.pop_front();
        const double span = f.t - buf_.front().t;
        if (span < width_ * min_cover || span > width_ + max_gap_s) return std::nullopt;
        return Reading{distance(buf_.front(), f) / Seconds{span}, Seconds{span}};
    }
private:
    double width_;
    int rejected_ = 0;
    boost::circular_buffer<Fix> buf_;
};
}  // namespace ls
