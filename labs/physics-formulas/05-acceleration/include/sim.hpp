// Simulated driving: a known true acceleration, so that every detector can be scored.
// Nothing here is a measurement of a real vehicle, sensor or road.
#pragma once
#include "acceleration.hpp"
#include <boost/random/mersenne_twister.hpp>
#include <boost/random/normal_distribution.hpp>
#include <boost/random/uniform_01.hpp>
#include <algorithm>
#include <cmath>
#include <vector>

namespace sim {
constexpr double dt = 0.01;          // truth and accelerometer at 100 Hz
constexpr double g = 9.80665;        // standard gravity, m/s^2

struct Truth {
    std::vector<double> v;       // speed, m/s
    std::vector<double> a;       // acceleration along the road, m/s^2
    std::vector<double> grade;   // road slope as rise over run, positive uphill
    int stops = 0;               // braking manoeuvres generated
};

class Rng {
public:
    explicit Rng(unsigned seed) : gen_(seed) {}
    double uniform(double lo, double hi) { return lo + (hi - lo) * u_(gen_); }
    double normal(double sd) { return sd * n_(gen_); }
private:
    boost::random::mt19937 gen_;
    boost::random::uniform_01<double> u_;
    boost::random::normal_distribution<double> n_{0.0, 1.0};
};

// Trips made of: speed up, cruise, brake. Braking is a trapezium in deceleration with smooth ramps.
// Shares: 70 % gentle (0.8 to 2.5 m/s^2), 15 % borderline (2.5 to 3.5), 15 % harsh (4 to 8).
inline Truth drive(unsigned seed, double hours) {
    Rng r(seed);
    Truth tr;
    const auto total = static_cast<std::size_t>(hours * 3600 / dt);
    double v = 0, grade = 0, grade_left = 0;
    auto step = [&](double a) {
        if (grade_left <= 0) { grade = r.uniform(-0.08, 0.08); grade_left = r.uniform(30, 120); }
        grade_left -= dt;
        double next = v + a * dt;
        if (next < 0) { a = -v / dt; next = 0; }
        v = next;
        tr.v.push_back(v); tr.a.push_back(a); tr.grade.push_back(grade);
    };
    auto ease = [](double x) { return 0.5 - 0.5 * std::cos(3.14159265358979323846 * x); };
    while (tr.v.size() < total) {
        const double target = r.uniform(30, 110) / 3.6;
        const double up = r.uniform(0.8, 2.0);
        while (v < target - 0.05 && tr.v.size() < total) step(std::min(up, (target - v) / 0.8));
        const double cruise = r.uniform(5, 40), period = r.uniform(4, 12), swing = r.uniform(0.0, 0.5);
        for (double t = 0; t < cruise; t += dt) step(swing * std::sin(6.283185307179586 * t / period));
        const double kind = r.uniform(0, 1);
        const double peak = kind < 0.70 ? r.uniform(0.8, 2.5) : kind < 0.85 ? r.uniform(2.5, 3.5) : r.uniform(4.0, 8.0);
        const double rise = r.uniform(0.3, 0.8), hold = r.uniform(0.5, 2.5), fall = r.uniform(0.3, 0.8);
        ++tr.stops;
        for (double t = 0; t < rise && v > 0; t += dt) step(-peak * ease(t / rise));
        for (double t = 0; t < hold && v > 0; t += dt) step(-peak);
        for (double t = 0; t < fall && v > 0; t += dt) step(-peak * ease(1 - t / fall));
        for (double t = 0, wait = r.uniform(1, 5); t < wait; t += dt) step(0);
    }
    return tr;
}

// Ground truth events: true deceleration at or above `on` for at least `hold` seconds.
inline std::vector<acc::Event> true_events(const Truth& tr, double on, double hold) {
    std::vector<acc::Event> out;
    std::size_t i = 0;
    while (i < tr.a.size()) {
        if (-tr.a[i] < on) { ++i; continue; }
        std::size_t j = i;
        double peak = 0;
        while (j < tr.a.size() && -tr.a[j] >= on) { peak = std::max(peak, -tr.a[j]); ++j; }
        if ((j - i) * dt >= hold - 1e-9) out.push_back({i * dt, (j - 1) * dt, peak});
        i = j;
    }
    return out;
}

struct SpeedSensor {
    double rate_hz;        // samples per second
    double noise_mps;      // standard deviation of the speed error
    double step_mps;       // quantisation step, 0 for none
    double loss;           // probability that a sample never arrives
};

// Samples the true speed. The same seed gives the same noise.
inline std::vector<acc::Sample> sample(const Truth& tr, const SpeedSensor& s, unsigned seed) {
    Rng r(seed);
    std::vector<acc::Sample> out;
    const auto every = static_cast<std::size_t>(std::llround(1.0 / (s.rate_hz * dt)));
    for (std::size_t i = 0; i < tr.v.size(); i += every) {
        double v = tr.v[i] + r.normal(s.noise_mps);
        if (s.step_mps > 0) v = std::round(v / s.step_mps) * s.step_mps;
        if (r.uniform(0, 1) < s.loss) continue;
        out.push_back({i * dt, std::max(v, 0.0)});
    }
    return out;
}

// Longitudinal accelerometer at 100 Hz: reads a + g sin(theta), plus vibration.
inline std::vector<double> accelerometer(const Truth& tr, double vibration_sd, unsigned seed) {
    Rng r(seed);
    std::vector<double> out(tr.a.size());
    for (std::size_t i = 0; i < out.size(); ++i)
        out[i] = tr.a[i] + g * std::sin(std::atan(tr.grade[i])) + r.normal(vibration_sd);
    return out;
}
}  // namespace sim
