// Experiments of the article. Every number quoted in the text is printed by this program.
#include "acceleration.hpp"
#include "score.hpp"
#include "sim.hpp"
#include <boost/math/differentiation/lanczos_smoothing.hpp>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>

using acc::Method;
namespace {
constexpr double ON = 3.0, OFF = 2.0, MERGE = 1.0, HOLD = 0.5;   // choices of this lab, not a standard
constexpr double HOURS = 200.0;
constexpr unsigned DRIVE_SEED = 2027, NOISE_SEED = 7;

std::vector<acc::Event> detect(const std::vector<acc::Sample>& xs, Method m, double window, double max_gap,
                               double on = ON) {
    acc::Estimator est(m, window, max_gap);
    acc::BrakingDetector det(on, std::min(OFF, on), MERGE);
    for (const auto& s : xs) {
        const auto rejected = est.rejected();
        if (auto a = est.push(s)) det.push(s.t, *a);
        else if (est.rejected() == rejected) det.reset();   // a dropped sample does not end an event
    }
    return det.events();
}

// Accelerometer path: trailing mean over `window`, optionally removing a known slope.
std::vector<acc::Event> detect_imu(const sim::Truth& tr, const std::vector<double>& imu, double window,
                                   bool remove_grade) {
    const auto n = static_cast<std::size_t>(std::llround(window / sim::dt));
    boost::circular_buffer<double> buf(n);
    acc::BrakingDetector det(ON, OFF, MERGE);
    double sum = 0;
    for (std::size_t i = 0; i < imu.size(); ++i) {
        const double x = remove_grade ? imu[i] - sim::g * std::sin(std::atan(tr.grade[i])) : imu[i];
        if (buf.full()) sum -= buf.front();
        buf.push_back(x); sum += x;
        if (buf.full()) det.push(i * sim::dt, (sum / n) * boost::units::si::meter_per_second_squared);
    }
    return det.events();
}

std::string row(const std::string& name, const score::Result& r) {
    std::ostringstream o;
    o << std::left << std::setw(40) << name << std::right << std::fixed << std::setprecision(1)
      << std::setw(8) << 100 * r.recall() << std::setw(8) << 100 * r.precision()
      << std::setw(10) << r.false_alarms / HOURS << std::setprecision(2)
      << std::setw(9) << r.median_delay << std::setw(9) << r.p95_delay << "\n";
    return o.str();
}
const char* HEAD = "case                                      recall%  prec.%   false/h  delay50  delay95\n";
}  // namespace

int main(int argc, char** argv) {
    const std::string dir = argc > 1 ? argv[1] : "results";
    std::ofstream out(dir + "/output.txt");
    if (!out) { std::cerr << "cannot write to " << dir << "\n"; return 1; }
    auto say = [&](const std::string& s) { std::cout << s; out << s; };
    std::ostringstream o;
    o << std::fixed;

    // 1. The formula on exact numbers.
    const auto a = acc::average_acceleration(acc::kmh(72), acc::kmh(36), acc::seconds(2.5));
    o << "1. 72 km/h to 36 km/h in 2.5 s: a = " << std::setprecision(2) << a.value() << " m/s^2 = "
      << a.value() / sim::g << " g\n\n";

    // 2. What one step of the speed reading does to (v - u) / t.
    o << "2. Change in a caused by one quantisation step of the speed, m/s^2\n"
      << "interval t    1 km/h   0.1 km/h  0.01 km/h\n";
    for (double t : {0.1, 0.2, 0.5, 1.0, 2.0}) {
        o << std::setw(8) << std::setprecision(1) << t << " s";
        for (double q : {1.0, 0.1, 0.01}) o << std::setw(10) << std::setprecision(3) << (q / 3.6) / t;
        o << "\n";
    }
    o << "\n2b. Two end points on whole km/h: the threshold of 3.0 m/s^2 really applied\n"
      << "window T   steps needed   effective m/s^2\n";
    for (int k = 8; k <= 16; ++k) {
        const double t = 0.1 * k, q = 1.0 / 3.6;
        const int steps = static_cast<int>(std::ceil(ON * t / q - 1e-9));
        o << std::setw(6) << std::setprecision(1) << t << " s" << std::setw(12) << steps << std::setw(17)
          << std::setprecision(3) << steps * q / t << "\n";
    }
    say(o.str()); o.str("");

    const sim::Truth tr = sim::drive(DRIVE_SEED, HOURS);
    const auto truth = sim::true_events(tr, ON, HOLD);
    o << "\n3. Simulated drive: " << std::setprecision(0) << HOURS << " h, seed " << DRIVE_SEED << ", "
      << tr.stops << " braking manoeuvres, " << truth.size() << " true harsh events (>= " << std::setprecision(1)
      << ON << " m/s^2 for >= " << HOLD << " s)\n";
    int border = 0;
    for (const auto& e : truth) border += e.peak < 3.5;
    o << "   of which borderline (peak below 3.5 m/s^2): " << border << "\n";
    say(o.str()); o.str("");

    const sim::SpeedSensor can{10, 0.03, 0.01 / 3.6, 0.0};     // wheel speed on the bus, fine steps
    const sim::SpeedSensor obd{10, 0.03, 1.0 / 3.6, 0.0};      // whole km/h
    const sim::SpeedSensor gnss1{1, 0.10, 0.0, 0.0};           // GNSS Doppler speed, 1 Hz
    const auto xs_can = sim::sample(tr, can, NOISE_SEED);
    const auto xs_obd = sim::sample(tr, obd, NOISE_SEED);
    const auto xs_gnss = sim::sample(tr, gnss1, NOISE_SEED);

    say(std::string("\n4. Three signals, detectors compared (late match allowed: window + 0.5 s)\n") + HEAD);
    struct Sig { const char* name; const std::vector<acc::Sample>* xs; double gap; std::vector<double> windows; };
    const Sig sigs[] = {{"bus 10 Hz fine", &xs_can, 0.35, {0.1, 0.5, 1.0}},
                        {"bus 10 Hz 1 km/h", &xs_obd, 0.35, {0.1, 0.5, 1.0}},
                        {"GNSS 1 Hz", &xs_gnss, 2.5, {1.0, 2.0}}};
    for (const auto& s : sigs)
        for (double w : s.windows)
            for (Method m : {Method::endpoints, Method::least_squares}) {
                std::ostringstream name;
                name << s.name << ", " << std::fixed << std::setprecision(1) << w << " s, "
                     << (m == Method::endpoints ? "ends" : "fit");
                say(row(name.str(), score::match(truth, detect(*s.xs, m, w, s.gap), w + 0.5)));
            }

    // 4b. What were the false alarms? Strongest true deceleration around each one.
    {
        const auto ev = detect(xs_obd, Method::least_squares, 1.0, 0.35);
        int n = 0, near = 0, moderate = 0, brief = 0;
        for (const auto& e : ev) {
            if (score::match(truth, {e}, 1.5).found) continue;
            ++n;
            double peak = 0;
            const auto lo = static_cast<std::size_t>(std::max(0.0, e.start - 1.5) / sim::dt);
            const auto hi = std::min(tr.a.size() - 1, static_cast<std::size_t>(e.end / sim::dt));
            for (std::size_t i = lo; i <= hi; ++i) peak = std::max(peak, -tr.a[i]);
            if (peak >= ON) ++brief; else if (peak >= 2.5) ++near; else ++moderate;
        }
        o << "\n4b. False alarms of the bus 1 km/h, 1.0 s, fit detector: " << n << "\n"
          << "    true peak 3.0 or more but shorter than 0.5 s: " << brief << "\n"
          << "    true peak 2.5 to 3.0 m/s^2: " << near << "\n"
          << "    true peak below 2.5 m/s^2: " << moderate << "\n";
        say(o.str()); o.str("");
    }

    // 5. Window sweep, used for the figure.
    std::ofstream sweep(dir + "/window_sweep.csv");
    sweep << "signal,method,window_s,recall,precision,false_per_hour,delay50,delay95\n";
    for (const auto& s : {std::pair{"fine", &xs_can}, std::pair{"kmh1", &xs_obd}})
        for (Method m : {Method::endpoints, Method::least_squares})
            for (int k = 1; k <= 20; ++k) {
                const double w = 0.1 * k;
                const auto r = score::match(truth, detect(*s.second, m, w, 0.35), w + 0.5);
                sweep << s.first << ',' << (m == Method::endpoints ? "ends" : "fit") << ',' << w << ',' << r.recall()
                      << ',' << r.precision() << ',' << r.false_alarms / HOURS << ',' << r.median_delay << ','
                      << r.p95_delay << '\n';
            }

    // 6. Threshold sweep at one window.
    say(std::string("\n6. Threshold of the detector (truth unchanged), bus 1 km/h, 1.0 s, fit\n") + HEAD);
    for (double on : {2.5, 2.75, 3.0, 3.25, 3.5}) {
        std::ostringstream name;
        name << "threshold " << std::fixed << std::setprecision(2) << on << " m/s^2";
        say(row(name.str(), score::match(truth, detect(xs_obd, Method::least_squares, 1.0, 0.35, on), 1.5)));
    }

    // 7. Lost samples: real time stamps against an assumed interval.
    say(std::string("\n7. Lost samples, bus fine, 0.5 s window, fit\n") + HEAD);
    for (double loss : {0.0, 0.05, 0.20}) {
        auto sensor = can; sensor.loss = loss;
        const auto xs = sim::sample(tr, sensor, NOISE_SEED);
        std::ostringstream name;
        name << "loss " << std::fixed << std::setprecision(0) << 100 * loss << " %, real time stamps";
        say(row(name.str(), score::match(truth, detect(xs, Method::least_squares, 0.5, 0.35), 1.0)));
        // wrong on purpose: pretends every sample arrived exactly 0.1 s after the one before
        auto faked = xs;
        for (std::size_t i = 0; i < faked.size(); ++i) faked[i].t = 0.1 * i;
        auto ev = detect(faked, Method::least_squares, 0.5, 0.35);
        for (auto& e : ev) {   // put the events back on the real clock to score them
            e.start = xs[static_cast<std::size_t>(std::llround(e.start * 10))].t;
            e.end = xs[static_cast<std::size_t>(std::llround(e.end * 10))].t;
        }
        name.str("");
        name << "loss " << 100 * loss << " %, assumed 0.1 s";
        say(row(name.str(), score::match(truth, ev, 1.0)));
    }

    // 8. Accelerometer and road grade.
    const auto imu = sim::accelerometer(tr, 0.5, NOISE_SEED);
    say(std::string("\n8. Accelerometer 100 Hz, grade up to 8 %, trailing mean\n") + HEAD);
    for (double w : {0.1, 0.5, 1.0}) {
        for (bool fix : {false, true}) {
            std::ostringstream name;
            name << std::fixed << std::setprecision(1) << w << " s, " << (fix ? "grade removed" : "raw");
            say(row(name.str(), score::match(truth, detect_imu(tr, imu, w, fix), w + 0.5)));
        }
    }
    o << "gravity along an 8 % grade: " << std::setprecision(2) << sim::g * std::sin(std::atan(0.08)) << " m/s^2\n";
    say(o.str()); o.str("");

    // 9. Offline: the Lanczos derivative of Boost.Math, centred, 10 Hz.
    say(std::string("\n9. Offline, centred Lanczos derivative (Boost.Math), bus 10 Hz\n") + HEAD);
    for (const auto& s : {std::pair{"fine", &xs_can}, std::pair{"1 km/h", &xs_obd}})
        for (std::size_t n : {3u, 5u, 8u}) {
            std::vector<double> v; for (const auto& p : *s.second) v.push_back(p.v);
            boost::math::differentiation::discrete_lanczos_derivative<double> d(0.1, n, 3);
            acc::BrakingDetector det(ON, OFF, MERGE);
            for (std::size_t i = n; i + n < v.size(); ++i)   // a full window on both sides
                det.push((*s.second)[i].t, d(v, i) * boost::units::si::meter_per_second_squared);
            std::ostringstream name;
            name << s.first << ", half width " << n << " (" << std::fixed << std::setprecision(1) << n * 0.1 << " s)";
            auto r = score::match(truth, det.events(), 0.5);
            r.median_delay += n * 0.1;   // the value at t is only known n samples later
            r.p95_delay += n * 0.1;
            say(row(name.str(), r));
        }

    // 10. Does the choice depend on the drive? Five other seeds.
    say("\n10. Five other drives of 200 h, bus 1 km/h, 1.0 s, fit: min and max\n");
    double rmin = 1, rmax = 0, pmin = 1, pmax = 0;
    for (unsigned seed = 1; seed <= 5; ++seed) {
        const auto t2 = sim::drive(seed, HOURS);
        const auto r = score::match(sim::true_events(t2, ON, HOLD),
                                    detect(sim::sample(t2, obd, 100 + seed), Method::least_squares, 1.0, 0.35), 1.5);
        rmin = std::min(rmin, r.recall()); rmax = std::max(rmax, r.recall());
        pmin = std::min(pmin, r.precision()); pmax = std::max(pmax, r.precision());
    }
    o << "recall " << std::setprecision(1) << 100 * rmin << " to " << 100 * rmax << " %, precision "
      << 100 * pmin << " to " << 100 * pmax << " %\n";
    say(o.str()); o.str("");

    // One stop, for the signature figure: the first harsh event with a high peak.
    for (const auto& e : truth) {
        if (e.peak < 6.0 || e.start < 100) continue;
        std::ofstream one(dir + "/one_stop.csv");
        one << "t,v_true,a_true,v_kmh1,a_ends01,a_fit10\n";
        acc::Estimator two(Method::endpoints, 0.1, 0.35), fit(Method::least_squares, 1.0, 0.35);
        for (std::size_t k = 0; k < xs_obd.size(); ++k) {
            const auto& s = xs_obd[k];
            const auto x = two.push(s); const auto y = fit.push(s);
            if (s.t < e.start - 3 || s.t > e.end + 3) continue;
            const auto i = static_cast<std::size_t>(std::llround(s.t / sim::dt));
            one << s.t - e.start << ',' << tr.v[i] << ',' << tr.a[i] << ',' << s.v << ','
                << (x ? x->value() : 0) << ',' << (y ? y->value() : 0) << '\n';
        }
        break;
    }
    return 0;
}
