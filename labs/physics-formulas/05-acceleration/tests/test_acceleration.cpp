#define BOOST_TEST_MODULE acceleration
#include <boost/test/unit_test.hpp>
#include <limits>
#include "acceleration.hpp"
#include "score.hpp"
#include "sim.hpp"

using namespace acc;
using boost::units::si::meter_per_second_squared;

BOOST_AUTO_TEST_CASE(formula_and_units) {
    BOOST_CHECK_CLOSE(average_acceleration(kmh(72), kmh(36), seconds(2.5)).value(), -4.0, 1e-9);
    BOOST_CHECK_THROW(average_acceleration(mps(1), mps(2), seconds(0)), std::domain_error);
    BOOST_CHECK_THROW(average_acceleration(mps(1), mps(2), seconds(-1)), std::domain_error);
}
BOOST_AUTO_TEST_CASE(constant_braking_is_recovered_by_both_methods) {
    for (Method m : {Method::endpoints, Method::least_squares}) {
        Estimator e(m, 0.5, 0.35);
        std::optional<Accel> a;
        for (int i = 0; i <= 10; ++i) a = e.push({i * 0.1, 20.0 - 4.0 * i * 0.1});
        BOOST_REQUIRE(a.has_value());
        BOOST_CHECK_CLOSE(a->value(), -4.0, 1e-6);
    }
}
BOOST_AUTO_TEST_CASE(no_value_until_the_window_is_covered_and_after_a_hole) {
    Estimator e(Method::endpoints, 0.5, 0.35);
    for (int i = 0; i < 5; ++i) BOOST_CHECK(!e.push({i * 0.1, 10}).has_value());
    BOOST_CHECK(e.push({0.5, 10}).has_value());
    BOOST_CHECK(!e.push({3.0, 2}).has_value());     // 2.5 s hole: nothing is computed across it
}
BOOST_AUTO_TEST_CASE(bad_samples_are_rejected) {
    Estimator e(Method::endpoints, 0.5, 0.35);
    e.push({1.0, 10});
    e.push({1.0, 11});                                            // duplicate stamp
    e.push({0.5, 11});                                            // out of order
    e.push({1.1, -1});                                            // negative speed
    e.push({1.2, std::numeric_limits<double>::quiet_NaN()});
    BOOST_CHECK_EQUAL(e.rejected(), 4u);
}
BOOST_AUTO_TEST_CASE(hysteresis_and_merge) {
    BrakingDetector d(3.0, 2.0, 1.0);
    auto p = [&](double t, double a) { d.push(t, a * meter_per_second_squared); };
    p(0.0, -3.5); p(0.1, -2.5); p(0.2, -1.0); p(0.5, -4.0); p(0.6, 0.0); p(5.0, -3.1);
    BOOST_REQUIRE_EQUAL(d.events().size(), 2u);
    BOOST_CHECK_CLOSE(d.events()[0].peak, 4.0, 1e-9);
    BOOST_CHECK_THROW(BrakingDetector(2.0, 3.0, 1.0), std::invalid_argument);
}
BOOST_AUTO_TEST_CASE(scoring_counts_each_detection_once) {
    const std::vector<Event> truth{{10, 11, 5}, {20, 21, 5}};
    const auto r = score::match(truth, {{10.4, 10.8, 4}, {15, 15.2, 4}}, 1.0);
    BOOST_CHECK_EQUAL(r.found, 1);
    BOOST_CHECK_EQUAL(r.false_alarms, 1);
    BOOST_CHECK_CLOSE(r.median_delay, 0.4, 1e-9);
}
BOOST_AUTO_TEST_CASE(simulation_is_repeatable_and_physical) {
    const auto a = sim::drive(3, 0.2), b = sim::drive(3, 0.2);
    BOOST_CHECK(a.v == b.v);
    for (std::size_t i = 0; i < a.v.size(); ++i) {
        BOOST_CHECK_GE(a.v[i], 0.0);
        BOOST_CHECK_LE(std::abs(a.a[i]), 8.0 + 1e-9);
    }
}
