// Simulation: a fixed warehouse route (ground truth), the encoders that observe it, and the UMBmark square.
#pragma once
#include "odometry.hpp"
#include <boost/random/mersenne_twister.hpp>
#include <boost/random/normal_distribution.hpp>
#include <boost/random/uniform_01.hpp>
#include <algorithm>
#include <array>
#include <vector>

namespace sim {
using namespace odo;
constexpr double pi = std::numbers::pi;

inline Geometry nominal(std::int64_t cpr = 4096) {
    return {metres(0.080), metres(0.080), metres(0.500), ticks(cpr)};
}

struct Robot {                 // departures of the real machine from the drawing (teaching values)
    double scale = 1.0;        // mean wheel diameter, actual / nominal
    double Ed = 1.0;           // right diameter / left diameter
    double Eb = 1.0;           // wheel base, actual / nominal
    double slip = 0.0;         // standard deviation of wheel reading noise after 1 m, metres
    Geometry actual(std::int64_t cpr) const {
        Geometry g = nominal(cpr);
        g.radius_left = g.radius_left * (scale * 2.0 / (1.0 + Ed));
        g.radius_right = g.radius_right * (scale * 2.0 * Ed / (1.0 + Ed));
        g.base = g.base * Eb;
        return g;
    }
};

// ------------------------------------------------------------------ the route
struct Segment { double ds, dth, seconds; };          // centre travel, heading change (constant twist)

struct Route {
    std::vector<Segment> seg;
    std::vector<double> pick_times;
    Pose start{2.0, 2.0, 0.0};
    double seconds = 0;
    void add(double ds, double dth, double t) { seg.push_back({ds, dth, t}); seconds += t; }
    void line(double len) { add(len, 0, len / 1.2); }                       // 1.2 m/s
    void arc(double angle) { add(0.8 * std::abs(angle), angle, 0.8 * std::abs(angle) / 0.6); }  // radius 0.8 m
    void spin(double angle) { add(0, angle, std::abs(angle) / 1.5); }        // 1.5 rad/s
    void pick(double side) {                                                 // face the shelf, wait, face back
        spin(side * pi / 2); add(0, 0, 3.0); pick_times.push_back(seconds); add(0, 0, 3.0); spin(-side * pi / 2);
    }
    Pose truth(double t) const {
        Pose p = start;
        for (const auto& s : seg) {
            const double f = s.seconds > 0 ? std::clamp(t / s.seconds, 0.0, 1.0) : 1.0;
            p = advance(p, metres(f * (s.ds - 0.25 * s.dth)), metres(f * (s.ds + 0.25 * s.dth)), metres(0.5), Method::arc);
            if (t <= s.seconds) break;
            t -= s.seconds;
        }
        return p;
    }
    double travelled(double t) const {
        double d = 0;
        for (const auto& s : seg) {
            d += std::abs(s.ds) * (s.seconds > 0 ? std::clamp(t / s.seconds, 0.0, 1.0) : 1.0);
            if (t <= s.seconds) break;
            t -= s.seconds;
        }
        return d;
    }
};

// Six aisles (x = 5, 9, ..., 25 m), cross aisles at y = 2 and y = 16 m. Leaves the dock at (2, 2),
// picks once in each aisle and parks 0.4 m from where it started.
inline Route warehouse() {
    Route r;
    const double q = pi / 2, R = 0.8;
    const std::array<double, 6> pick_y{9.0, 7.0, 12.0, 5.0, 10.0, 8.0};
    r.line(5 - R - 2);
    for (int i = 0; i < 6; ++i) {
        const bool north = i % 2 == 0;
        r.arc(north ? q : -q);
        const double from = north ? 2 + R : 16 - R, to = north ? 16 - R : 2 + R;
        r.line(std::abs(pick_y[i] - from));
        r.pick(i % 3 == 0 ? 1.0 : -1.0);
        r.line(std::abs(to - pick_y[i]));
        if (i < 5) { r.arc(north ? -q : q); r.line(4 - 2 * R); }
    }
    r.arc(-q);
    r.line(25 - R - 2.4);
    return r;
}

// ------------------------------------------------------------------ encoders
struct Sample { double t, left_rad, right_rad; std::uint16_t left, right; };

// Reads both wheels at `hz`. left_rad / right_rad are the same readings before quantisation.
inline std::vector<Sample> read_encoders(const Route& r, const Robot& bot, std::int64_t cpr, double hz,
                                         unsigned seed, double offset = 0.0) {
    boost::random::mt19937 rng(seed);
    boost::random::normal_distribution<double> gauss;
    boost::random::uniform_01<double> uni;
    const Geometry g = bot.actual(cpr);
    const double b = g.base.value();
    constexpr double cell = 0.05;                    // slip noise is drawn per 5 cm of wheel travel
    struct Wheel { std::vector<double> travel{0}, noise{0}, reading{0}; };
    Wheel w[2];
    std::vector<double> time{0};
    for (const auto& s : r.seg) {                    // wheel travel at every segment end
        time.push_back(time.back() + s.seconds);
        for (int k = 0; k < 2; ++k) {
            const double d = s.ds + (k == 0 ? -0.5 : 0.5) * s.dth * b;
            w[k].travel.push_back(w[k].travel.back() + std::abs(d));
            w[k].reading.push_back(w[k].reading.back() + d);
        }
    }
    for (auto& wheel : w) {
        const auto cells = static_cast<std::size_t>(wheel.travel.back() / cell) + 2;
        for (std::size_t i = 1; i <= cells; ++i)
            wheel.noise.push_back(wheel.noise.back() + bot.slip * std::sqrt(cell) * gauss(rng));
    }
    const double phase[2] = {uni(rng), uni(rng)};    // position of the first tick edge
    auto at = [&](int k, double t) {
        std::size_t i = 0;
        while (i + 2 < time.size() && t > time[i + 1]) ++i;
        const double f = time[i + 1] > time[i] ? std::clamp((t - time[i]) / (time[i + 1] - time[i]), 0.0, 1.0) : 1.0;
        const double u = std::lerp(w[k].travel[i], w[k].travel[i + 1], f) / cell;
        const auto c = static_cast<std::size_t>(u);
        return std::lerp(w[k].reading[i], w[k].reading[i + 1], f) + std::lerp(w[k].noise[c], w[k].noise[c + 1], u - c);
    };
    const double radius[2] = {g.radius_left.value(), g.radius_right.value()};
    auto count = [&](int k, double m) {
        const double c = std::floor(phase[k] + m / (2 * pi * radius[k]) * static_cast<double>(cpr));
        return static_cast<std::uint16_t>(static_cast<std::int64_t>(c));
    };
    std::vector<Sample> out;
    for (long i = 0;; ++i) {
        const double t = std::min(r.seconds, std::max(0.0, (static_cast<double>(i) - offset) / hz));
        const double l = at(0, t), rr = at(1, t);
        out.push_back({t, l / radius[0], rr / radius[1], count(0, l), count(1, rr)});
        if (t >= r.seconds) break;
    }
    return out;
}

// ------------------------------------------------------------------ one run of the estimator
struct Result {
    double end_error = 0, max_error = 0, rms_error = 0, heading_deg = 0, travelled = 0, displacement = 0;
    std::vector<Pose> estimate;
};

struct Markers { double spacing = 0, sigma_xy = 0.005, sigma_th = 0.5 * pi / 180; };  // spacing 0 = none

inline Result run(const Route& r, const std::vector<Sample>& z, const Geometry& believed, Method m,
                  Markers mk = {}, unsigned seed = 1, bool quantised = true) {
    boost::random::mt19937 rng(seed + 7919);
    boost::random::normal_distribution<double> gauss;
    Odometer od(believed, m, r.start, z[0].left, z[0].right);
    Result out;
    out.estimate.push_back(r.start);
    double sum2 = 0, next_marker = mk.spacing;
    for (std::size_t i = 1; i < z.size(); ++i) {
        if (quantised) od.read(z[i].left, z[i].right);
        else od.move((z[i].left_rad - z[i - 1].left_rad) * believed.radius_left,
                     (z[i].right_rad - z[i - 1].right_rad) * believed.radius_right);
        const Pose t = r.truth(z[i].t);
        const double e = error_m(od.pose(), t);
        out.max_error = std::max(out.max_error, e);
        sum2 += e * e;
        out.estimate.push_back(od.pose());
        if (mk.spacing > 0 && r.travelled(z[i].t) >= next_marker) {
            od.fix({t.x + mk.sigma_xy * gauss(rng), t.y + mk.sigma_xy * gauss(rng), t.theta + mk.sigma_th * gauss(rng)});
            next_marker += mk.spacing;
        }
    }
    const Pose t = r.truth(r.seconds);
    out.end_error = error_m(od.pose(), t);
    out.rms_error = std::sqrt(sum2 / static_cast<double>(z.size() - 1));
    out.heading_deg = std::remainder(od.pose().theta - t.theta, 2 * pi) * 180 / pi;
    out.travelled = od.travelled();
    out.displacement = norm(od.displacement());
    return out;
}

// ------------------------------------------------------------------ UMBmark (Borenstein and Feng, 1996)
struct Offset { double x, y; };     // return position error: measured minus odometry

// One 4 x 4 m square. The robot steers by its odometry, so the odometry says it is back at (0, 0).
// Wheel rotations follow from what the software believes; the floor sees the real wheels.
inline Offset square(const Geometry& believed, const Robot& bot, int direction, boost::random::mt19937& rng,
                     double measure_sigma = 0.002) {
    boost::random::normal_distribution<double> gauss;
    const Geometry real = bot.actual(4096);
    Pose p{};
    auto drive = [&](double sl, double sr, int steps) {      // nominal wheel travel as the software sees it
        for (int i = 0; i < steps; ++i) {
            const double l = sl / steps * (real.radius_left.value() / believed.radius_left.value()) + bot.slip * std::sqrt(std::abs(sl) / steps) * gauss(rng);
            const double r = sr / steps * (real.radius_right.value() / believed.radius_right.value()) + bot.slip * std::sqrt(std::abs(sr) / steps) * gauss(rng);
            p = advance(p, metres(l), metres(r), real.base, Method::arc);
        }
    };
    const double half = 0.5 * believed.base.value() * pi / 2 * direction;   // +1 = counter clockwise
    for (int leg = 0; leg < 4; ++leg) { drive(4.0, 4.0, 40); drive(-half, half, 10); }
    return {p.x + measure_sigma * gauss(rng), p.y + measure_sigma * gauss(rng)};
}

struct UmbMark {
    std::array<Offset, 5> cw{}, ccw{};
    Offset cg_cw{}, cg_ccw{};
    double e_max = 0, alpha_deg = 0, beta_deg = 0, Ed = 1, Eb = 1;
    Geometry corrected{};
};

inline UmbMark umbmark(const Geometry& believed, const Robot& bot, unsigned seed, double measure_sigma = 0.002) {
    boost::random::mt19937 rng(seed);
    UmbMark u;
    constexpr double L = 4.0;
    for (int i = 0; i < 5; ++i) u.cw[i] = square(believed, bot, -1, rng, measure_sigma);
    for (int i = 0; i < 5; ++i) u.ccw[i] = square(believed, bot, +1, rng, measure_sigma);
    for (int i = 0; i < 5; ++i) {                                        // eq. 3.2: centres of gravity
        u.cg_cw.x += u.cw[i].x / 5; u.cg_cw.y += u.cw[i].y / 5;
        u.cg_ccw.x += u.ccw[i].x / 5; u.cg_ccw.y += u.ccw[i].y / 5;
    }
    u.e_max = std::max(std::hypot(u.cg_cw.x, u.cg_cw.y), std::hypot(u.cg_ccw.x, u.cg_ccw.y));   // eq. 3.4
    const double bx = (u.cg_cw.x - u.cg_ccw.x) / (-4 * L), by = (u.cg_cw.y + u.cg_ccw.y) / (-4 * L);  // 4.20
    const double ax = (u.cg_cw.x + u.cg_ccw.x) / (-4 * L), ay = (u.cg_cw.y - u.cg_ccw.y) / (-4 * L);  // 4.24
    const double beta = 0.5 * (bx + by), alpha = 0.5 * (ax + ay);   // radians; the paper averaged x and y
    const double b = believed.base.value();
    if (beta != 0.0) {
        const double R = (L / 2) / std::sin(beta / 2);                   // eq. 4.21
        u.Ed = (R + b / 2) / (R - b / 2);                                // eq. 4.22
    }
    u.Eb = (pi / 2) / (pi / 2 - alpha);                                  // eq. 4.27
    u.alpha_deg = alpha * 180 / pi;
    u.beta_deg = beta * 180 / pi;
    u.corrected = believed;
    u.corrected.base = believed.base * u.Eb;                             // eq. 4.26
    u.corrected.radius_left = believed.radius_left * (2 / (u.Ed + 1));   // eq. 4.31
    u.corrected.radius_right = believed.radius_right * (2 / (1 / u.Ed + 1));  // eq. 4.32
    return u;
}

// The paper assumes the scaling error is measured first with a tape: drive 10 m straight and compare.
inline Geometry tape_measure(const Robot& bot, unsigned seed) {
    boost::random::mt19937 rng(seed + 104729);
    boost::random::normal_distribution<double> gauss;
    const Geometry real = bot.actual(4096);
    Geometry g = nominal();
    const double mean = 0.5 * (real.radius_left.value() + real.radius_right.value());
    const double measured = 10.0 * mean / 0.080 + 0.003 * gauss(rng);    // 3 mm tape reading error
    g.radius_left = g.radius_left * (measured / 10.0);
    g.radius_right = g.radius_right * (measured / 10.0);
    return g;
}

}  // namespace sim
