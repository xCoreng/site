#define BOOST_TEST_MODULE displacement
#include <boost/test/unit_test.hpp>
#include "sim.hpp"
#include <limits>

using namespace sim;
namespace tt = boost::test_tools;

template <class A, class B> concept Addable = requires(A a, B b) { a + b; };
static_assert(Addable<Metres, Metres>);
static_assert(!Addable<Metres, Ticks>, "metres and encoder ticks must not mix");

BOOST_AUTO_TEST_CASE(counter_wraps_both_ways) {
    BOOST_TEST(counter_delta(10, 65530).value() == 16);
    BOOST_TEST(counter_delta(65530, 10).value() == -16);
    BOOST_TEST(counter_delta(32767, 0).value() == 32767);
    BOOST_TEST(counter_delta(32768, 0).value() == -32768);   // half range: direction is ambiguous
}

BOOST_AUTO_TEST_CASE(zero_rotation_is_a_straight_line) {
    for (auto m : {Method::euler, Method::midpoint, Method::arc}) {
        const Pose p = advance({}, metres(1), metres(1), metres(0.5), m);
        BOOST_TEST(p.x == 1.0, tt::tolerance(1e-12));
        BOOST_TEST(p.y == 0.0);
    }
    const Pose p = advance({}, metres(1), metres(1 + 1e-15), metres(0.5), Method::arc);
    BOOST_TEST(std::isfinite(p.x));
}

BOOST_AUTO_TEST_CASE(exact_arc_reaches_the_quarter_circle_in_one_step) {
    const double R = 2, b = 0.5, q = pi / 2;
    const Metres l = metres((R - b / 2) * q), r = metres((R + b / 2) * q);
    const Pose arc = advance({}, l, r, metres(b), Method::arc);
    BOOST_TEST(arc.x == R, tt::tolerance(1e-12));
    BOOST_TEST(arc.y == R, tt::tolerance(1e-12));
    const Pose mid = advance({}, l, r, metres(b), Method::midpoint);
    BOOST_TEST(std::hypot(mid.x, mid.y) == R * q, tt::tolerance(1e-12));   // arc length used as chord
}

BOOST_AUTO_TEST_CASE(invalid_input_is_rejected) {
    Geometry g = nominal();
    g.base = metres(0);
    BOOST_CHECK_THROW(g.validate(), std::invalid_argument);
    g = nominal();
    g.radius_right = metres(-0.08);
    BOOST_CHECK_THROW(g.validate(), std::invalid_argument);
    g = nominal(-4096);
    BOOST_CHECK_THROW(g.validate(), std::invalid_argument);
    BOOST_CHECK_THROW(advance({}, metres(1), metres(1), metres(-0.5), Method::arc), std::invalid_argument);
    const double nan = std::numeric_limits<double>::quiet_NaN();
    BOOST_CHECK_THROW(Odometer(nominal(), Method::arc, {nan, 0, 0}, 0, 0), std::invalid_argument);
    Odometer od(nominal(), Method::arc, {}, 0, 0);
    BOOST_CHECK_THROW(od.fix({0, 0, std::numeric_limits<double>::infinity()}), std::invalid_argument);
    BOOST_TEST(od.pose().theta == 0.0);      // the rejected fix changed nothing
    g = nominal(0);
    BOOST_CHECK_THROW(g.validate(), std::invalid_argument);
    g = nominal();
    g.radius_left = metres(std::numeric_limits<double>::quiet_NaN());
    BOOST_CHECK_THROW(Odometer(g, Method::arc, {}, 0, 0), std::invalid_argument);
    BOOST_CHECK_THROW(advance({}, metres(std::numeric_limits<double>::infinity()), metres(0), metres(0.5), Method::arc),
                      std::invalid_argument);
}

BOOST_AUTO_TEST_CASE(closed_square_has_no_displacement_but_16_metres_of_path) {
    Odometer od(nominal(), Method::arc, {}, 0, 0);
    for (int i = 0; i < 4; ++i) {
        od.move(metres(4), metres(4));
        od.move(metres(-0.25 * pi / 2), metres(0.25 * pi / 2));
    }
    BOOST_TEST(norm(od.displacement()) < 1e-12);
    BOOST_TEST(od.travelled() == 16.0, tt::tolerance(1e-12));
}

BOOST_AUTO_TEST_CASE(route_ends_0_4_m_from_the_dock) {
    const Route r = warehouse();
    const Pose p = r.truth(r.seconds);
    BOOST_TEST(p.x == 2.4, tt::tolerance(1e-9));
    BOOST_TEST(p.y == 2.0, tt::tolerance(1e-9));
    BOOST_TEST(r.travelled(r.seconds) == 125.48, tt::tolerance(1e-4));
}

BOOST_AUTO_TEST_CASE(encoders_of_a_perfect_robot_reproduce_the_route_across_counter_wraps) {
    const Route r = warehouse();
    const auto z = read_encoders(r, Robot{}, 4096, 50, 3);
    const Result res = run(r, z, nominal(), Method::arc);
    BOOST_TEST(res.max_error < 0.05);
    BOOST_TEST(res.travelled == r.travelled(r.seconds), tt::tolerance(1e-2));
    BOOST_TEST(r.travelled(r.seconds) / (2 * pi * 0.08) * 4096 > 10 * 65536.0);   // many wraps happened
}

BOOST_AUTO_TEST_CASE(umbmark_recovers_injected_errors_without_noise) {
    for (const Robot bot : {Robot{1, 1.002, 1.01, 0}, Robot{1, 0.997, 0.99, 0}}) {
        const UmbMark u = umbmark(nominal(), bot, 1, 0.0);
        BOOST_TEST(u.Ed == bot.Ed, tt::tolerance(3e-4));
        BOOST_TEST(u.Eb == bot.Eb, tt::tolerance(1e-3));
        BOOST_TEST(umbmark(u.corrected, bot, 2, 0.0).e_max < 0.2 * u.e_max);
    }
}

BOOST_AUTO_TEST_CASE(a_marker_fix_bounds_the_drift) {
    const Route r = warehouse();
    const auto z = read_encoders(r, Robot{1, 1, 1.01, 0}, 4096, 50, 1);
    const Result none = run(r, z, nominal(), Method::arc);
    const Result marked = run(r, z, nominal(), Method::arc, {2.0});
    BOOST_TEST(marked.max_error < 0.2 * none.max_error);
}
