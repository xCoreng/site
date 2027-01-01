#define BOOST_TEST_MODULE average_speed
#include <boost/test/unit_test.hpp>
#include "road.hpp"
#include "sim.hpp"
#include <limits>

using namespace sim;
namespace tt = boost::test_tools;

static const double nan_ = std::numeric_limits<double>::quiet_NaN();
static const double inf_ = std::numeric_limits<double>::infinity();
static Section section() {
    return {metres(10000), metres(10), from_kmh(100), from_kmh(0), from_kmh(250), seconds(3600)};
}
static Passage at(const char* plate, double s, double bound = 0.05, bool ok = true) {
    return {plate, stamp(s), seconds(bound), ok};
}

BOOST_AUTO_TEST_CASE(only_full_utc_stamps_are_accepted) {
    BOOST_TEST(parse_utc("2027-01-01T09:00:00.125Z").has_value());
    BOOST_TEST(parse_utc("2028-02-29T00:00:00.000Z").has_value());
    for (const char* bad : {"", "2027-01-01T09:00:00Z", "2027-01-01T09:00:00.125", "2027-01-01T09:00:00.125-03:00",
                            "2027-01-01 09:00:00.125Z", "2027-02-29T09:00:00.000Z", "2027-13-01T09:00:00.000Z",
                            "2027-01-01T24:00:00.000Z", "2027-01-01T09:60:00.000Z", "2016-12-31T23:59:60.000Z",
                            "2027-01-01T09:00:00.125Z ", "+027-01-01T09:00:00.125Z", "1000-01-01T09:00:00.000Z"})
        BOOST_TEST(!parse_utc(bad).has_value(), bad);
}

BOOST_AUTO_TEST_CASE(lower_bound_never_exceeds_the_truth_while_the_bounds_hold) {
    std::mt19937 rng(1);
    std::uniform_real_distribution<double> v(5, 70), extra(0, 30), err(-0.05, 0.05), survey(-10, 10), start(0, 1000);
    const auto s = section();
    int checked = 0;
    for (int i = 0; i < 200000; ++i) {
        const double shortest_true = 10000 + survey(rng), path = shortest_true + extra(rng);
        const double speed = v(rng), t0 = start(rng), t1 = t0 + path / speed;
        const auto e = estimate(s, at("A", t0 + err(rng)), at("A", t1 + err(rng)));
        BOOST_REQUIRE(e.has_value());
        BOOST_REQUIRE(e->lower.value() <= speed * (1 + 1e-12));
        ++checked;
    }
    BOOST_TEST(checked == 200000);
}

BOOST_AUTO_TEST_CASE(a_clock_outside_its_bound_breaks_the_guarantee) {   // the assumption, stated as a test
    const auto e = estimate(section(), at("A", 0.0), at("A", 364.0 - 4.0));  // true average 98.9 km/h
    BOOST_REQUIRE(e.has_value());
    BOOST_TEST(kmh(e->lower) > 99.8);
    BOOST_TEST(kmh(e->lower) > 10000 / 364.0 * 3.6);
}

BOOST_AUTO_TEST_CASE(no_duration_no_speed) {
    const auto s = section();
    BOOST_TEST(!estimate(s, at("A", 10), at("A", 10)).has_value());
    BOOST_TEST(!estimate(s, at("A", 10), at("A", 9)).has_value());
    BOOST_TEST(!estimate(s, at("A", 10), at("A", 10.1)).has_value());          // inside the clock bounds
    BOOST_TEST(!estimate(s, at("A", 10, -1), at("A", 400)).has_value());
    BOOST_TEST(!estimate(s, at("A", 10, nan_), at("A", 400)).has_value());
    BOOST_TEST(!estimate(s, at("A", 10, inf_), at("A", 400)).has_value());
    Passage p = at("A", 0);
    p.utc = pt::ptime();                                                        // not_a_date_time
    BOOST_TEST(!estimate(s, p, at("A", 400)).has_value());
}

BOOST_AUTO_TEST_CASE(bad_sections_are_refused) {
    for (int k = 0; k < 6; ++k) {
        Section s = section();
        if (k == 0) s.shortest = metres(0);
        if (k == 1) s.shortest_bound = metres(-1);
        if (k == 2) s.limit = from_kmh(0);
        if (k == 3) s.implausible = from_kmh(90);
        if (k == 4) s.max_age = seconds(1e30);
        if (k == 5) s.margin = from_kmh(nan_);
        BOOST_CHECK_THROW(Matcher{s}, std::invalid_argument);
    }
}

BOOST_AUTO_TEST_CASE(verdicts) {
    Matcher m(section());
    BOOST_TEST((m.exit(at("NONE", 400)).verdict == Verdict::no_entry));
    m.entry(at("SLOW", 0));
    const auto slow = m.exit(at("SLOW", 400));                                  // 90 km/h
    BOOST_TEST((slow.verdict == Verdict::within_limit));
    BOOST_TEST(!slow.speed.has_value());                                        // nothing kept
    BOOST_TEST(m.open_entries() == 0u);
    m.entry(at("FAST", 0));
    const auto fast = m.exit(at("FAST", 300));                                  // 120 km/h
    BOOST_TEST((fast.verdict == Verdict::review_candidate));
    BOOST_TEST(kmh(fast.speed->lower) < 120.0);
    BOOST_TEST(kmh(fast.speed->lower) > 119.8);
    m.entry(at("CLON", 0));
    BOOST_TEST((m.exit(at("CLON", 100)).verdict == Verdict::implausible));      // 360 km/h
    m.entry(at("TWIN", 0));
    BOOST_TEST((m.entry(at("TWIN", 200)) == Verdict::entry_ambiguous));
    BOOST_TEST((m.exit(at("TWIN", 300)).verdict == Verdict::ambiguous));
    BOOST_TEST((m.entry(at("BAD1", 0, 0.05, false)) == Verdict::sync_failed));
    BOOST_TEST((m.exit(at("BAD1", 300)).verdict == Verdict::no_entry));
    m.entry(at("BAD2", 0));
    BOOST_TEST((m.exit(at("BAD2", 300, 0.05, false)).verdict == Verdict::sync_failed));
    m.entry(at("BACK", 500));
    BOOST_TEST((m.exit(at("BACK", 400)).verdict == Verdict::bad_time));
}

BOOST_AUTO_TEST_CASE(old_entries_are_deleted_and_a_bad_clock_cannot_delete_them) {
    Matcher m(section());
    m.entry(at("ONE", 0));
    m.entry(at("TWO", 1800));
    m.entry(at("LATE", 1e7, 0.05, false));
    m.exit(at("X", 1e7, 0.05, false));
    BOOST_TEST(m.open_entries() == 2u);
    m.purge(stamp(3601));
    BOOST_TEST(m.open_entries() == 1u);
    m.purge(stamp(1e6));
    BOOST_TEST(m.open_entries() == 0u);
}

BOOST_AUTO_TEST_CASE(average_over_legs) {
    const Leg halves[] = {{metres(5000), from_kmh(130)}, {metres(5000), from_kmh(80)}};
    BOOST_TEST(kmh(average_over(halves, halves + 2)) == 2 * 130.0 * 80 / 210, tt::tolerance(1e-12));
    const Leg bad[] = {{metres(10), from_kmh(0)}};
    BOOST_CHECK_THROW(average_over(bad, bad + 1), std::invalid_argument);
    BOOST_CHECK_THROW(average_over(halves, halves), std::invalid_argument);
}

BOOST_AUTO_TEST_CASE(road_lengths_are_ordered) {
    const double c = road::length(road::trace(0)), in = road::length(road::trace(1.8, true));
    BOOST_TEST(road::chord(road::trace(0)) < in);
    BOOST_TEST(in < road::length(road::trace(1.8)));
    BOOST_TEST(in < road::length(road::trace(-1.8)));
    BOOST_TEST(in < c);
    // analytic check of the centre line: straights + radius x total turn
    BOOST_TEST(c == 8700 + 600 * 225 * 3.14159265358979323846 / 180, tt::tolerance(1e-6));
}

BOOST_AUTO_TEST_CASE(posix_time_does_not_know_leap_seconds) {             // a known gap, kept visible
    const auto a = parse_utc("2016-12-31T23:59:50.000Z"), b = parse_utc("2017-01-01T00:00:10.000Z");
    BOOST_TEST((*b - *a).total_seconds() == 20);                            // 21 SI seconds elapsed
}
