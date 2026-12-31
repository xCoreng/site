// Experiments of "Displacement" (xCoreng). Simulated data, fixed seeds. Usage: displacement <results dir>
#include "sim.hpp"
#include <boost/format.hpp>
#include <boost/version.hpp>
#include <fstream>
#include <iostream>
#include <string>

using namespace sim;
using boost::format;

namespace {
double quantile(std::vector<double> v, double q) {
    std::sort(v.begin(), v.end());
    const double i = q * static_cast<double>(v.size() - 1);
    const auto k = static_cast<std::size_t>(i);
    return k + 1 < v.size() ? std::lerp(v[k], v[k + 1], i - static_cast<double>(k)) : v[k];
}
double median(const std::vector<double>& v) { return quantile(v, 0.5); }
double p95(const std::vector<double>& v) { return quantile(v, 0.95); }

constexpr int seeds = 200;
constexpr double rate = 50.0;
// Slip noise 0.5 mm after 1 m: chosen so that the spread of UMBmark return errors is of the order
// Borenstein and Feng reported (about 25 mm). A teaching value.
constexpr double slip_k = 0.0005;
const Robot as_built{1.005, 1.002, 1.010, slip_k};     // the single robot shown in the figures

struct Stats { std::vector<double> end, max, rms, path_pct, heading; };
void collect(Stats& s, const Result& r, double truth_len) {
    s.end.push_back(r.end_error);
    s.max.push_back(r.max_error);
    s.rms.push_back(r.rms_error);
    s.path_pct.push_back(100 * (r.travelled - truth_len) / truth_len);
    s.heading.push_back(std::abs(r.heading_deg));
}
}  // namespace

int main(int argc, char** argv) {
    const std::string dir = argc > 1 ? argv[1] : ".";
    std::ofstream out(dir + "/output.txt");
    auto say = [&](const std::string& line) { out << line << '\n'; std::cout << line << '\n'; };
    auto csv = [&](const std::string& name, const std::string& header) {
        std::ofstream f(dir + "/" + name);
        f << header << '\n';
        return f;
    };

    const Route route = warehouse();
    const double length = route.travelled(route.seconds);
    const Pose last = route.truth(route.seconds);
    const Point disp(last.x - route.start.x, last.y - route.start.y);

    say("SIMULATED DATA, fixed seeds. Displacement and odometry of a warehouse robot.");
    say((format("Boost %1%.%2%.%3%, C++ %4%") % (BOOST_VERSION / 100000) % (BOOST_VERSION / 100 % 1000) % (BOOST_VERSION % 100) % __cplusplus).str());
    say("Nominal robot: wheel radius 0.080 m, wheel base 0.500 m, 4096 counts per wheel revolution, 16-bit counter.");

    say("\n[1] Displacement and distance travelled (ground truth)");
    say("  checkpoint   time_s  distance_m   dx_m    dy_m  |disp|_m  |disp|/distance");
    std::vector<std::pair<std::string, double>> checkpoints;
    for (std::size_t i = 0; i < route.pick_times.size(); ++i)
        checkpoints.emplace_back("pick " + std::to_string(i + 1), route.pick_times[i]);
    checkpoints.emplace_back("parked", route.seconds);
    for (const auto& [name, t] : checkpoints) {
        const Pose p = route.truth(t);
        const double d = route.travelled(t), dx = p.x - route.start.x, dy = p.y - route.start.y;
        say((format("  %-10s %8.1f %11.2f %7.2f %7.2f %9.2f %10.3f") % name % t % d % dx % dy % std::hypot(dx, dy) % (std::hypot(dx, dy) / d)).str());
    }
    {
        Path path;                                  // Boost.Geometry: length of the sampled path
        auto f = csv("route.csv", "t,x,y,theta,distance,displacement");
        for (double t = 0;; t += 0.1) {
            const double tt = std::min(t, route.seconds);
            const Pose p = route.truth(tt);
            boost::geometry::append(path, Point(p.x, p.y));
            f << format("%.2f,%.4f,%.4f,%.4f,%.4f,%.4f\n") % tt % p.x % p.y % p.theta % route.travelled(tt) %
                     std::hypot(p.x - route.start.x, p.y - route.start.y);
            if (t >= route.seconds) break;
        }
        say((format("  route: %.2f m in %.1f s; boost::geometry::length of the 10 Hz polyline %.2f m; net displacement (%.2f, %.2f) m, %.2f m")
             % length % route.seconds % boost::geometry::length(path) % disp.x() % disp.y() % norm(disp)).str());
    }
    say("  the same trip looked at less often (straight lines between position samples):");
    say("   sample_every_s  polyline_length_m  |disp|_m  |disp|/length");
    auto fs = csv("sampling_length.csv", "every_s,length,disp");
    for (double every : {0.1, 1.0, 5.0, 10.0, 30.0, 60.0}) {
        Path path;
        for (int i = 0;; ++i) {
            const double t = std::min(i * every, route.seconds);
            const Pose p = route.truth(t);
            boost::geometry::append(path, Point(p.x, p.y));
            if (t >= route.seconds) break;
        }
        const double len = boost::geometry::length(path), d = boost::geometry::distance(path.front(), path.back());
        say((format("   %14.1f %18.2f %9.2f %13.4f") % every % len % d % (d / len)).str());
        fs << format("%g,%.3f,%.3f\n") % every % len % d;
    }

    say("\n[2] Pose update rule and sampling rate (exact wheel angles, no quantisation, no noise, nominal robot)");
    say("  50 sampling phases per cell; largest position error along the route, median (95th percentile), metres");
    say("   rate_Hz        euler                midpoint             exact arc");
    auto fi = csv("integration.csv", "rate,method,max_median,max_p95,end_median");
    const char* names[] = {"euler", "midpoint", "arc"};
    for (double hz : {1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0}) {
        std::string line = (format("  %7.0f") % hz).str();
        for (int m = 0; m < 3; ++m) {
            std::vector<double> mx, end;
            for (int k = 0; k < 50; ++k) {
                const auto z = read_encoders(route, Robot{}, 4096, hz, 1, k / 50.0);
                const Result r = run(route, z, nominal(), static_cast<Method>(m), {}, 1, false);
                mx.push_back(r.max_error);
                end.push_back(r.end_error);
            }
            fi << format("%g,%s,%.6g,%.6g,%.6g\n") % hz % names[m] % median(mx) % p95(mx) % median(end);
            line += (format("  %8.5f (%8.5f)") % median(mx) % p95(mx)).str();
        }
        say(line);
    }

    say("\n[3] One error source at a time (exact arc, 50 Hz, 200 seeds), metres: median (95th percentile)");
    say("  case                         end error          max error on route   heading_end_deg");
    struct Case { const char* name; Robot bot; std::int64_t cpr; };
    const Case cases[] = {
        {"counts 4096 only", {}, 4096},       {"counts 256 only", {}, 256},       {"counts 64 only", {}, 64},
        {"slip noise 0.5 mm/sqrt(m)", {1, 1, 1, slip_k}, 4096},
        {"both wheels 0.5 % larger", {1.005, 1, 1, 0}, 4096},
        {"right wheel 0.2 % larger", {1, 1.002, 1, 0}, 4096},
        {"wheel base 1 % wider", {1, 1, 1.01, 0}, 4096},
        {"all of them", as_built, 4096}};
    auto fe = csv("errors.csv", "case,end_median,end_p95,max_median,max_p95,heading_median");
    for (const auto& c : cases) {
        Stats s;
        for (int seed = 1; seed <= seeds; ++seed)
            collect(s, run(route, read_encoders(route, c.bot, c.cpr, rate, seed), nominal(c.cpr), Method::arc), length);
        say((format("  %-30s %6.3f (%6.3f)    %6.3f (%6.3f)    %6.2f") % c.name % median(s.end) % p95(s.end) % median(s.max) % p95(s.max) % median(s.heading)).str());
        fe << format("%s,%.5f,%.5f,%.5f,%.5f,%.4f\n") % c.name % median(s.end) % p95(s.end) % median(s.max) % p95(s.max) % median(s.heading);
    }

    say("\n[3b] Quantisation alone on a straight line (perfect robot, 64 counts, 50 Hz, 20 seeds), end error in metres");
    say("   distance_m    mean    worst");
    for (double len : {10.0, 100.0, 1000.0}) {
        Route line;
        line.line(len);
        double sum = 0, worst = 0;
        for (int seed = 1; seed <= 20; ++seed) {
            const Result r = run(line, read_encoders(line, {}, 64, rate, seed), nominal(64), Method::arc);
            sum += r.end_error;
            worst = std::max(worst, r.end_error);
        }
        say((format("   %10.0f %7.3f %8.3f") % len % (sum / 20) % worst).str());
    }

    say("\n[4] Distance travelled is a sum of magnitudes: error of the estimated distance, per cent (median, 200 seeds)");
    say("  nominal geometry, exact arc; true distance above");
    say("  counts/rev   noise      2 Hz      10 Hz     50 Hz    200 Hz   | end displacement error at 200 Hz, m");
    auto fl = csv("path_length.csv", "cpr,slip,rate,path_err_pct,end_err_m");
    for (std::int64_t cpr : {64, 256, 4096})
        for (double slip : {0.0, slip_k}) {
            std::string line = (format("  %8d   %-6s") % cpr % (slip > 0 ? "slip" : "none")).str();
            double last_end = 0;
            for (double hz : {2.0, 10.0, 50.0, 200.0}) {
                Stats s;
                for (int seed = 1; seed <= seeds; ++seed)
                    collect(s, run(route, read_encoders(route, {1, 1, 1, slip}, cpr, hz, seed), nominal(cpr), Method::arc), length);
                line += (format("  %+8.3f") % median(s.path_pct)).str();
                last_end = median(s.end);
                fl << format("%d,%g,%g,%.5f,%.5f\n") % cpr % slip % hz % median(s.path_pct) % median(s.end);
            }
            say(line + (format("   | %.3f") % last_end).str());
        }

    {
        Route straight = route;                     // the same route with the 12 turns on the spot removed
        for (auto& s : straight.seg)
            if (s.ds == 0) s.dth = 0;
        const double with = run(route, read_encoders(route, {}, 64, 200, 1), nominal(64), Method::arc).travelled;
        const double without = run(straight, read_encoders(straight, {}, 64, 200, 1), nominal(64), Method::arc).travelled;
        say((format("  64 counts, 200 Hz, seed 1: estimated distance %.3f m with turns on the spot, %.3f m without (true %.3f m)")
             % with % without % length).str());
    }

    say("\n[5] UMBmark (4 x 4 m square, 5 runs each way) on the robot of the figures");
    {
        const Geometry taped = tape_measure(as_built, 1);
        const UmbMark raw = umbmark(nominal(), as_built, 1);
        const UmbMark cal = umbmark(taped, as_built, 1);
        const UmbMark check = umbmark(cal.corrected, as_built, 2);
        say((format("  injected:   Ed = %.4f, Eb = %.4f, mean diameter scale = %.4f") % as_built.Ed % as_built.Eb % as_built.scale).str());
        say((format("  recovered:  Ed = %.4f, Eb = %.4f (alpha %.3f deg, beta %.3f deg), tape scale %.4f")
             % cal.Ed % cal.Eb % cal.alpha_deg % cal.beta_deg % (taped.radius_left.value() / 0.080)).str());
        say((format("  Emax,syst uncalibrated %.0f mm; after tape and UMBmark, fresh runs, %.0f mm") % (1000 * raw.e_max) % (1000 * check.e_max)).str());
        say((format("  centres of gravity uncalibrated, mm: cw (%.0f, %.0f) ccw (%.0f, %.0f)")
             % (1000 * raw.cg_cw.x) % (1000 * raw.cg_cw.y) % (1000 * raw.cg_ccw.x) % (1000 * raw.cg_ccw.y)).str());
        auto spread = [](const std::array<Offset, 5>& runs, const Offset& cg) {
            double s2 = 0;
            for (const auto& o : runs) s2 += std::pow(o.x - cg.x, 2) + std::pow(o.y - cg.y, 2);
            return 1000 * std::sqrt(s2 / 4);
        };
        say((format("  run to run standard deviation of the return position, mm: cw %.0f, ccw %.0f")
             % spread(raw.cw, raw.cg_cw) % spread(raw.ccw, raw.cg_ccw)).str());
        auto fu = csv("umbmark.csv", "stage,direction,x_mm,y_mm");
        for (const auto& [stage, u] : {std::pair{"before", &raw}, std::pair{"after", &check}})
            for (int i = 0; i < 5; ++i) {
                fu << format("%s,cw,%.2f,%.2f\n") % stage % (1000 * u->cw[i].x) % (1000 * u->cw[i].y);
                fu << format("%s,ccw,%.2f,%.2f\n") % stage % (1000 * u->ccw[i].x) % (1000 * u->ccw[i].y);
            }
        // the estimated trajectories of the figures
        const auto z = read_encoders(route, as_built, 4096, rate, 1);
        for (const auto& [name, g] : {std::pair{"estimate_nominal.csv", nominal()}, std::pair{"estimate_calibrated.csv", cal.corrected}}) {
            const Result r = run(route, z, g, Method::arc);
            auto f = csv(name, "x,y");
            for (std::size_t i = 0; i < r.estimate.size(); i += 5) f << format("%.4f,%.4f\n") % r.estimate[i].x % r.estimate[i].y;
            f << format("%.4f,%.4f\n") % r.estimate.back().x % r.estimate.back().y;
            say((format("  %-24s end error %.3f m, max error %.3f m, estimated distance %.2f m, estimated |disp| %.3f m (true %.3f m)")
                 % std::string(name).substr(0, std::string(name).size() - 4) % r.end_error % r.max_error % r.travelled % r.displacement % norm(disp)).str());
        }
    }

    say("\n[6] 200 robots with random geometry (scale sd 0.4 %, Ed sd 0.2 %, Eb sd 0.8 %, slip 0.5 mm/sqrt(m))");
    std::vector<Robot> fleet;
    std::vector<Geometry> calibrated;
    std::vector<double> before, after, ed_err, eb_err;
    {
        boost::random::mt19937 rng(2026);
        boost::random::normal_distribution<double> gauss;
        for (int i = 0; i < seeds; ++i) {
            Robot bot;
            bot.scale = 1 + 0.004 * gauss(rng);
            bot.Ed = 1 + 0.002 * gauss(rng);
            bot.Eb = 1 + 0.008 * gauss(rng);
            bot.slip = slip_k;
            const UmbMark raw = umbmark(nominal(), bot, 10 + i);
            const UmbMark cal = umbmark(tape_measure(bot, 10 + i), bot, 10 + i);
            const UmbMark check = umbmark(cal.corrected, bot, 100000 + i);
            fleet.push_back(bot);
            calibrated.push_back(cal.corrected);
            before.push_back(1000 * raw.e_max);
            after.push_back(1000 * check.e_max);
            ed_err.push_back(100 * std::abs(cal.Ed - bot.Ed));
            eb_err.push_back(100 * std::abs(cal.Eb - bot.Eb));
        }
    }
    say((format("  Emax,syst, mm: before %.0f (%.0f), after %.0f (%.0f)") % median(before) % p95(before) % median(after) % p95(after)).str());
    say((format("  recovery error: Ed %.3f %% (%.3f), Eb %.3f %% (%.3f)") % median(ed_err) % p95(ed_err) % median(eb_err) % p95(eb_err)).str());

    say("\n[7] Floor markers: pose replaced by a fix (sd 5 mm, 0.5 deg) every N metres; 200 robots; metres, median (95th percentile)");
    say("  spacing_m    nominal geometry: max error      rms error       calibrated: max error         rms error     end error");
    auto fm = csv("markers.csv", "spacing,geometry,max_median,max_p95,rms_median,end_median");
    for (double spacing : {0.0, 40.0, 20.0, 10.0, 5.0, 2.0, 1.0}) {
        Stats raw, cal;
        for (int i = 0; i < seeds; ++i) {
            const auto z = read_encoders(route, fleet[i], 4096, rate, 500 + i);
            collect(raw, run(route, z, nominal(), Method::arc, {spacing}, i), length);
            collect(cal, run(route, z, calibrated[i], Method::arc, {spacing}, i), length);
        }
        say((format("  %7s      %7.3f (%7.3f)   %7.3f         %7.3f (%7.3f)   %7.3f    %7.3f")
             % (spacing > 0 ? std::to_string(static_cast<int>(spacing)) : "none")
             % median(raw.max) % p95(raw.max) % median(raw.rms) % median(cal.max) % p95(cal.max) % median(cal.rms) % median(cal.end)).str());
        fm << format("%g,nominal,%.5f,%.5f,%.5f,%.5f\n") % spacing % median(raw.max) % p95(raw.max) % median(raw.rms) % median(raw.end);
        fm << format("%g,calibrated,%.5f,%.5f,%.5f,%.5f\n") % spacing % median(cal.max) % p95(cal.max) % median(cal.rms) % median(cal.end);
    }
}
