#define BOOST_TEST_MODULE linear_speed
#include <boost/test/unit_test.hpp>
#include "tracks.hpp"
#include "window.hpp"
using namespace ls;
namespace tt = boost::test_tools;

// A ship going north along a meridian near 56 N: one arc minute of latitude every `minute_s` seconds.
static std::vector<Fix> north(int n, double step_s, double kn) {
    std::vector<Fix> t;
    const double metres_per_degree = distance({0, 10, 55.5, 0, 0}, {0, 10, 56.5, 0, 0}).v;
    for (int i = 0; i < n; ++i) {
        const double s = i * step_s, d = from_knots(kn).mps * s;
        t.push_back({s, 10.0, 56.0 + d / metres_per_degree, static_cast<float>(kn), 0});
    }
    return t;
}
BOOST_AUTO_TEST_CASE(units_and_window) {
    BOOST_TEST((Metres{1852} / Seconds{3600}).knots() == 1.0, tt::tolerance(1e-12));
    BOOST_CHECK_THROW(Metres{1} / Seconds{0}, std::domain_error);
    BOOST_CHECK_THROW(Metres{1} / Seconds{-1}, std::domain_error);
}
BOOST_AUTO_TEST_CASE(geodesic_degree_of_latitude_at_the_equator) {
    BOOST_TEST(distance({0, 0, 0, 0, 0}, {0, 0, 1, 0, 0}).v == 110574.4, tt::tolerance(2e-5));
}
BOOST_AUTO_TEST_CASE(three_estimators_agree_on_a_straight_steady_track) {
    const auto t = north(31, 10, 12.0);
    for (const Speed v : {chord_speed(t), path_speed(t), fitted_speed(t)})
        BOOST_TEST(v.knots() == 12.0, tt::tolerance(1e-3));
    BOOST_TEST(mean_reported(t)->knots() == 12.0, tt::tolerance(1e-6));
}
BOOST_AUTO_TEST_CASE(chord_is_shorter_than_path_in_a_turn) {
    const std::vector<Fix> t = {{0, 10, 56, 6, 0}, {60, 10, 56.001, 6, 45}, {120, 10.002, 56.001, 6, 90}};
    BOOST_TEST(chord_speed(t).mps < path_speed(t).mps);
}
BOOST_AUTO_TEST_CASE(centred_window_refuses_gaps_and_short_cover) {
    auto t = north(31, 10, 12.0);
    BOOST_TEST(centred(t, 15, Seconds{120}).has_value());
    BOOST_TEST(!centred(t, 0, Seconds{120}).has_value());        // half the window is missing
    t.erase(t.begin() + 12, t.begin() + 20);                       // 90 s of silence
    BOOST_TEST(!centred(t, 11, Seconds{200}).has_value());
}
BOOST_AUTO_TEST_CASE(monitor_ignores_late_fixes_and_restarts_after_silence) {
    TrailingMonitor m(Seconds{60});
    const auto t = north(20, 10, 10.0);
    for (int i = 0; i < 10; ++i) m.push(t[i]);
    BOOST_TEST(!m.push(t[3]).has_value());
    const auto r = m.push(t[10]);
    BOOST_TEST(r->speed.knots() == 10.0, tt::tolerance(1e-3));
    BOOST_TEST(r->window.v == 60.0);
    BOOST_TEST(!m.push(t[19]).has_value());
}
BOOST_AUTO_TEST_CASE(monitor_rejects_jumps_and_starts_a_new_track_on_a_second_transmitter) {
    TrailingMonitor m(Seconds{60});
    auto t = north(30, 10, 10.0);
    for (int i = 0; i < 10; ++i) m.push(t[i]);
    Fix away = t[10]; away.lat += 1;
    BOOST_TEST(!m.push(away).has_value());                      // one teleport is ignored
    BOOST_TEST(m.push(t[11])->speed.knots() == 10.0, tt::tolerance(1e-3));
    for (std::size_t i = 12; i < t.size(); ++i) {                // the identifier moves 111 km and stays
        t[i].lat += 1;
        if (const auto r = m.push(t[i])) BOOST_TEST(r->speed.knots() < 10.1);   // never a speed across the cut
    }
}
BOOST_AUTO_TEST_CASE(cleaning_removes_repeats_and_teleports) {
    auto t = north(10, 10, 10.0);
    t.insert(t.begin() + 4, t[3]);
    Fix away = t[6]; away.t += 1; away.lat += 1;
    t.push_back(away);
    Counts c;
    const auto out = clean(t, c);
    BOOST_TEST(out.size() == 10u);
    BOOST_TEST(c.same_second == 1);
    BOOST_TEST(c.jumps == 1);
}
BOOST_AUTO_TEST_CASE(a_wrong_first_fix_does_not_poison_the_track) {
    auto t = north(20, 10, 10.0);
    t[0].lat = 10;   // the anchor is wrong
    Counts c;
    BOOST_TEST(clean(t, c).size() > 10u);
}
BOOST_AUTO_TEST_CASE(a_second_transmitter_breaks_the_track) {
    auto t = north(20, 10, 10.0);
    for (std::size_t i = 10; i < t.size(); ++i) t[i].lat += 1;   // same identifier, 111 km away
    Counts c;
    std::vector<std::size_t> breaks;
    const auto out = clean(t, c, &breaks);
    BOOST_REQUIRE(breaks.size() == 1u);
    BOOST_TEST(breaks[0] == 10u);
    BOOST_TEST(out.size() == 16u);   // four fixes are lost before the anchor moves
}
BOOST_AUTO_TEST_CASE(parser_and_sentinels) {
    Fleet fleet; Counts c;
    add_row("15/06/2024 00:00:10,Class A,219000001,56.0,10.0,x,0.0,102.3,360.0,,U,U,N,Cargo,,,190,", fleet, c);
    add_row("15/06/2024 00:00:10,Class A,219000002,91.0,10.0,x,0.0,1,1", fleet, c);
    add_row("15/06/2024 00:00:10,Base Station,2190047,56.0,10.0", fleet, c);
    BOOST_TEST(c.bad_position == 1);
    BOOST_TEST(c.class_a == 2);
    BOOST_TEST(std::isnan(fleet.at(219000001).fixes[0].sog));
    BOOST_TEST(fleet.at(219000001).length_m == 190);
    BOOST_TEST(!seconds_of_day("garbage").has_value());
}
BOOST_AUTO_TEST_CASE(rotation_term) {
    BOOST_TEST(rotation_speed(60, Metres{100}).mps == 1.745329, tt::tolerance(1e-5));
}
BOOST_AUTO_TEST_CASE(trailing_window_uses_only_the_past) {
    const auto t = north(31, 10, 12.0);
    const auto w = trailing_window(t, 15, Seconds{60});
    BOOST_TEST(w.has_value());
    BOOST_TEST(w->back().t == t[15].t);
    BOOST_TEST(w->front().t == t[15].t - 60);
    BOOST_TEST(!trailing_window(t, 0, Seconds{60}).has_value());
}
