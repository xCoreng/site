#define BOOST_TEST_MODULE position
#include <boost/test/unit_test.hpp>
#include "sim.hpp"
#include <limits>

using namespace sim;
namespace tt = boost::test_tools;

template <class A, class B> concept Addable = requires(A a, B b) { a + b; };
static_assert(Addable<Position, Delta>);
// "position + position does not compile" is checked by CMake (tests/must_not_compile.cpp).

static std::uint64_t frame(double x, unsigned life, bool err = false) {
    return encode({count_at(at(x)), static_cast<std::uint8_t>(life), err, false});
}
static const double nan_ = std::numeric_limits<double>::quiet_NaN();
// 0.501 s of agreeing frames, one per millisecond from t0: the tracker then reports a position.
static unsigned settle(Tracker& t, double x, double t0 = 0.0, unsigned life = 1) {
    for (int i = 0; i <= 500; ++i) t.feed(t0 + i * 0.001, frame(x, life++ & 63));
    return life & 63;
}
static double ms(int i) { return i * 0.001; }

BOOST_AUTO_TEST_CASE(tracker_rejects_what_it_should) {
    Tracker t(tape);
    BOOST_TEST(!t.position(0.0).has_value());                        // nothing received yet
    const unsigned l = settle(t, 1.0);                               // t = 0 .. 500 ms
    BOOST_REQUIRE(t.position(0.5).has_value());
    BOOST_TEST((t.feed(ms(501), frame(1.0, (l + 63) & 63)) == Verdict::stale_counter));   // repeated
    BOOST_TEST((t.feed(ms(502), frame(1.0, (l + 40) & 63)) == Verdict::stale_counter));   // old frame
    BOOST_TEST((t.feed(ms(503), frame(1.0, l) ^ 1) == Verdict::bad_crc));
    BOOST_TEST((t.feed(ms(504), frame(1.0, l, true)) == Verdict::sensor_error));
    BOOST_TEST((t.feed(ms(505), frame(3.0, l)) == Verdict::jump));
    BOOST_TEST((t.feed(ms(506), frame(-12.0, l)) == Verdict::outside_shaft));
    BOOST_TEST(t.position(ms(506))->value() == 1.0, tt::tolerance(1e-12));  // refusals changed nothing
    BOOST_TEST((t.feed(ms(507), frame(1.001, l)) == Verdict::accepted));
}

BOOST_AUTO_TEST_CASE(two_old_frames_cannot_alternate) {
    Tracker t(tape);
    settle(t, 1.0, 0.0, 5);
    Tracker u(tape);
    u.feed(0.0, frame(1.0, 5));
    BOOST_TEST((u.feed(ms(1), frame(1.0, 6)) == Verdict::accepted));
    BOOST_TEST((u.feed(ms(2), frame(1.0, 5)) == Verdict::stale_counter));
    BOOST_TEST((u.feed(ms(3), frame(1.0, 6)) == Verdict::stale_counter));
}

BOOST_AUTO_TEST_CASE(no_position_until_the_car_is_at_rest) {
    for (double v : {0.02, 0.3, 2.5}) {
        Tracker t(tape);
        for (int i = 0; i < 2000; ++i) t.feed(ms(i), frame(1.0 + v * ms(i), i & 63));
        BOOST_TEST(!t.position(ms(1999)).has_value(), "moving at " << v << " m/s");
    }
    Tracker slow(tape);                                              // the bound: 5 mm in 0.5 s
    for (int i = 0; i < 2000; ++i) slow.feed(ms(i), frame(1.0 + 0.008 * ms(i), i & 63));
    BOOST_TEST(slow.position(ms(1999)).has_value());
    Tracker t(tape);
    for (int i = 0; i < 500; ++i) t.feed(ms(i), frame(1.0, i & 63));
    BOOST_TEST(!t.position(ms(499)).has_value());                    // 499 ms is not enough
    t.feed(ms(500), frame(1.0, 500 & 63));
    BOOST_TEST(t.position(ms(500)).has_value());
    Tracker noisy(tape);                                             // a refused frame restarts the rest
    for (int i = 0; i < 900; ++i)
        noisy.feed(ms(i), i == 400 ? frame(1.0, i & 63) ^ 1 : frame(1.0, i & 63));
    BOOST_TEST(!noisy.position(ms(899)).has_value());
}

BOOST_AUTO_TEST_CASE(a_persistent_jump_is_never_accepted) {
    for (double jump : {0.0115, 0.025, 0.100, 0.150, 2.048}) {
        Tracker t(tape);
        unsigned life = settle(t, 1.0);
        for (int i = 501; i < 620; ++i)
            BOOST_TEST((t.feed(ms(i), frame(1.0 + jump, life++ & 63)) != Verdict::accepted));
        BOOST_TEST(!t.position(ms(619)).has_value());
        BOOST_TEST((levelling(t.position(ms(619)), at(1.0)) == Levelling::fault));
    }
}

BOOST_AUTO_TEST_CASE(known_limit_a_false_drift_below_the_speed_limit_passes) {
    Tracker t(tape);
    unsigned life = settle(t, 1.0);
    for (int i = 1; i <= 200; ++i)                                   // the reader drifts 3.5 mm per ms
        BOOST_TEST((t.feed(ms(500 + i), frame(1.0 + 0.0035 * i, life++ & 63)) == Verdict::accepted));
    BOOST_TEST(t.position(ms(700))->value() == 1.7, tt::tolerance(1e-9));  // wrong by 0.7 m, not seen
    Tracker u(tape);
    life = settle(u, 1.0);
    for (int i = 1; i <= 20; ++i) u.feed(ms(500 + i), frame(1.0 + 0.005 * i, life++ & 63));
    BOOST_TEST(!u.position(ms(520)).has_value());                    // 5 mm per ms is caught
}

BOOST_AUTO_TEST_CASE(a_frozen_or_backward_clock_loses_the_position) {
    for (double bad : {0.5, 0.2, nan_}) {
        Tracker t(tape);
        unsigned life = settle(t, 1.0);
        for (int i = 0; i < 1000; ++i) t.feed(bad, frame(2.0, life++ & 63));
        BOOST_TEST(!t.position(0.5).has_value());
    }
    Tracker t(tape);
    settle(t, 1.0);
    BOOST_TEST(!t.position(0.4).has_value());                        // "now" before the last sample
}

BOOST_AUTO_TEST_CASE(age_tells_how_stale_the_value_is) {
    Tracker t(tape);
    settle(t, 1.0);
    BOOST_TEST(*t.age(0.549) == 0.049, tt::tolerance(1e-9));
}

BOOST_AUTO_TEST_CASE(silence_loses_the_position_until_reacquired) {
    Tracker t(tape);
    unsigned life = settle(t, 2.0);
    BOOST_TEST(t.valid(0.549));
    BOOST_TEST(!t.valid(0.551));                                     // no frames at all
    BOOST_TEST((t.feed(0.552, frame(2.0, life)) == Verdict::lost));
    BOOST_TEST((levelling(t.position(0.56), at(2.0)) == Levelling::fault));
    t.reacquire();
    settle(t, 20.7, 10.0, life);                                     // whatever the sensor says now
    BOOST_TEST(t.position(10.5)->value() == 20.7, tt::tolerance(1e-12));
    Tracker u(tape);
    settle(u, 2.0);
    BOOST_TEST((u.feed(1.5, frame(4.0, 20)) == Verdict::lost));      // a late jump is not forgiven
    BOOST_TEST(!u.valid(nan_));
}

BOOST_AUTO_TEST_CASE(levelling_bands) {
    const Position f = at(7.9);
    BOOST_TEST((levelling(at(7.9 - 0.019), f) == Levelling::within));
    BOOST_TEST((levelling(at(7.9 - 0.021), f) == Levelling::relevel));
    BOOST_TEST((levelling(at(7.9 + 0.021), f) == Levelling::relevel));
    BOOST_TEST((levelling(at(7.9 + 0.25), f) == Levelling::fault));
    BOOST_TEST((levelling(at(nan_), f) == Levelling::fault));
    BOOST_TEST((levelling(std::nullopt, f) == Levelling::fault));
}

BOOST_AUTO_TEST_CASE(invalid_configuration_is_rejected) {
    BOOST_CHECK_THROW(Axis(0, 0.0), std::invalid_argument);
    BOOST_CHECK_THROW(Axis(0, nan_), std::invalid_argument);
    Limits l;
    l.v_max = nan_;
    BOOST_CHECK_THROW(Tracker(tape, l), std::invalid_argument);
    l = {};
    l.max_silence = std::numeric_limits<double>::infinity();
    BOOST_CHECK_THROW(Tracker(tape, l), std::invalid_argument);
    BOOST_CHECK_THROW(Landings({}), std::invalid_argument);
    BOOST_CHECK_THROW(Landings({{"a", at(1)}, {"b", at(1)}}), std::invalid_argument);
    BOOST_CHECK_THROW(rope_stretch(100, metres(-1)), std::invalid_argument);
    BOOST_TEST(building().nearest(at(-5.3)).label == "B2");
    BOOST_TEST(rope_stretch(1000, metres(56)).value() == 0.02746, tt::tolerance(1e-3));
}
