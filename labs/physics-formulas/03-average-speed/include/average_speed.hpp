// Average speed between two gantries: S = d / t, with the bounds on d and t carried through.
// Teaching code. It is not a type approved speed meter and must not be used to fine anybody.
#pragma once
#include <boost/date_time/posix_time/posix_time.hpp>
#include <boost/multi_index/hashed_index.hpp>
#include <boost/multi_index/member.hpp>
#include <boost/multi_index/ordered_index.hpp>
#include <boost/multi_index_container.hpp>
#include <boost/units/quantity.hpp>
#include <boost/units/systems/si.hpp>
#include <cmath>
#include <cstddef>
#include <optional>
#include <stdexcept>
#include <string>

namespace avs {
namespace bu = boost::units;
namespace pt = boost::posix_time;
using Length = bu::quantity<bu::si::length>;
using Seconds = bu::quantity<bu::si::time>;
using Speed = bu::quantity<bu::si::velocity>;

inline Length metres(double v) { return v * bu::si::meters; }
inline Seconds seconds(double v) { return v * bu::si::seconds; }
inline double kmh(Speed v) { return v.value() * 3.6; }
inline Speed from_kmh(double v) { return (v / 3.6) * bu::si::meters_per_second; }

// ---- time -----------------------------------------------------------------------------------------
// Accepts exactly "YYYY-MM-DDTHH:MM:SS.mmmZ". Local time, offsets, missing zone, second 60 and
// anything after the Z are refused: a duration is only computed from two stamps on the same scale.
inline std::optional<pt::ptime> parse_utc(const std::string& s) {
    if (s.size() != 24) return std::nullopt;
    const char* shape = "dddd-dd-ddTdd:dd:dd.dddZ";
    for (std::size_t i = 0; i < s.size(); ++i)
        if (shape[i] == 'd' ? (s[i] < '0' || s[i] > '9') : s[i] != shape[i]) return std::nullopt;
    const auto n = [&](int at, int len) { return std::stoi(s.substr(at, len)); };
    const int h = n(11, 2), m = n(14, 2), sec = n(17, 2);
    if (h > 23 || m > 59 || sec > 59) return std::nullopt;
    try {
        const boost::gregorian::date day(n(0, 4), n(5, 2), n(8, 2));   // throws on 30 February
        return pt::ptime(day, pt::hours(h) + pt::minutes(m) + pt::seconds(sec) + pt::milliseconds(n(20, 3)));
    } catch (const std::out_of_range&) { return std::nullopt; }
}

// ---- section and passages -------------------------------------------------------------------------
struct Section {
    Length shortest;          // surveyed shortest drivable path between the two detection fields
    Length shortest_bound;    // survey and detection field: the true value is not below shortest - bound
    Speed limit;
    Speed margin;             // enforcement policy, not physics
    Speed implausible;        // a lower bound above this is referred to a person, never to a fine
    Seconds max_age;          // an unmatched entry older than this is deleted
    void check() const {
        const double v[] = {shortest.value(), shortest_bound.value(), limit.value(), margin.value(),
                            implausible.value(), max_age.value()};
        for (double x : v)
            if (!std::isfinite(x) || x < 0) throw std::invalid_argument("section");
        if (!(shortest > shortest_bound) || !(limit.value() > 0) || !(implausible > limit) || !(max_age.value() > 0) ||
            max_age.value() > 86400)
            throw std::invalid_argument("section");
    }
};

struct Passage {
    std::string plate;
    pt::ptime utc;            // stamp of the gantry clock, truncated to 1 ms
    Seconds clock_bound;      // certified bound on |gantry clock - UTC| at this moment
    bool sync_ok;             // result of the gantry's synchronisation check at this moment
};

inline constexpr double stamp_resolution = 0.001;   // s

struct Estimate {
    Seconds t;                // measured
    Speed point;              // shortest / t
    Speed lower;              // (shortest - bound) / (t + both clock bounds + resolution)
};

// nullopt when no duration can be defended: exit not after entry once the clock bounds are allowed for.
inline std::optional<Estimate> estimate(const Section& s, const Passage& in, const Passage& out) {
    if (in.utc.is_special() || out.utc.is_special()) return std::nullopt;
    const double t = static_cast<double>((out.utc - in.utc).total_microseconds()) * 1e-6;
    const double slack = in.clock_bound.value() + out.clock_bound.value() + stamp_resolution;
    if (!std::isfinite(slack) || in.clock_bound.value() < 0 || out.clock_bound.value() < 0 || !(t - slack > 0))
        return std::nullopt;
    return Estimate{seconds(t), s.shortest / seconds(t), (s.shortest - s.shortest_bound) / seconds(t + slack)};
}

// ---- matching -------------------------------------------------------------------------------------
enum class Verdict {
    entry_stored, entry_ambiguous, no_entry, ambiguous, sync_failed, bad_time,
    within_limit, implausible, review_candidate
};

inline const char* name(Verdict v) {
    static const char* n[] = {"entry stored", "second entry: ambiguous", "no entry", "ambiguous plate",
                              "clock check failed", "no defensible duration", "within limit",
                              "implausible: refer", "candidate for human review"};
    return n[static_cast<int>(v)];
}

struct Result {
    Verdict verdict;
    std::optional<Estimate> speed;   // filled only when the record is kept
};

// Holds one open entry per plate and erases it as soon as the exit is decided. It keeps no record of any
// pair: a candidate or implausible pair returns its speed to the caller; a vehicle within the limit gets
// no speed. It trusts arrival order, and purges only when a healthy passage arrives or purge is called.
class Matcher {
public:
    explicit Matcher(Section s) : s_(s) { s_.check(); }

    // A passage from a gantry that failed its check is not stored and does not move the purge clock.
    Verdict entry(const Passage& p) {
        if (!p.sync_ok) return Verdict::sync_failed;
        if (p.utc.is_special()) return Verdict::bad_time;
        purge(p.utc);
        auto& by_plate = open_.get<0>();
        const auto it = by_plate.find(p.plate);
        if (it != by_plate.end()) {          // same plate twice: taking the later one would raise the speed
            by_plate.modify(it, [](Open& o) { o.ambiguous = true; });
            return Verdict::entry_ambiguous;
        }
        by_plate.insert(Open{p.plate, p.utc, p.clock_bound.value(), false});
        return Verdict::entry_stored;
    }

    Result exit(const Passage& p) {
        if (p.sync_ok) purge(p.utc);
        auto& by_plate = open_.get<0>();
        const auto it = by_plate.find(p.plate);
        if (it == by_plate.end()) return {Verdict::no_entry, std::nullopt};
        const Open o = *it;
        by_plate.erase(it);
        if (o.ambiguous) return {Verdict::ambiguous, std::nullopt};
        if (!p.sync_ok) return {Verdict::sync_failed, std::nullopt};
        const auto e = estimate(s_, Passage{o.plate, o.utc, seconds(o.bound), true}, p);
        if (!e) return {Verdict::bad_time, std::nullopt};
        if (e->lower > s_.implausible) return {Verdict::implausible, e};
        if (e->lower > s_.limit + s_.margin) return {Verdict::review_candidate, e};
        return {Verdict::within_limit, std::nullopt};
    }

    std::size_t open_entries() const { return open_.size(); }

    // Deletes entries older than max_age at "now". Also call it on a timer when the road is empty.
    void purge(pt::ptime now) {
        if (now.is_special()) return;
        auto& by_time = open_.get<1>();
        const auto cutoff = now - pt::microseconds(static_cast<long long>(s_.max_age.value() * 1e6));
        by_time.erase(by_time.begin(), by_time.lower_bound(cutoff));
    }

private:
    struct Open { std::string plate; pt::ptime utc; double bound; bool ambiguous; };
    using Table = boost::multi_index_container<
        Open, boost::multi_index::indexed_by<
                  boost::multi_index::hashed_unique<boost::multi_index::member<Open, std::string, &Open::plate>>,
                  boost::multi_index::ordered_non_unique<boost::multi_index::member<Open, pt::ptime, &Open::utc>>>>;
    Section s_;
    Table open_;
};

// ---- what an average says about the parts ---------------------------------------------------------
struct Leg { Length d; Speed v; };

// Total distance over total time. For equal distances this is the harmonic mean of the speeds.
template <class It>
Speed average_over(It first, It last) {
    Length d = metres(0);
    Seconds t = seconds(0);
    for (; first != last; ++first) {
        if (!(first->d.value() > 0) || !(first->v.value() > 0)) throw std::invalid_argument("leg");
        d += first->d;
        t += first->d / first->v;
    }
    if (!(t.value() > 0)) throw std::invalid_argument("no legs");
    return d / t;
}
}  // namespace avs
