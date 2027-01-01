// Experiments of "Linear speed, v = dS/dT" on one day of Danish AIS data.
// usage: linear_speed <aisdk-yyyy-mm-dd.csv> <results dir>
#include "tracks.hpp"
#include "window.hpp"
#include <boost/accumulators/accumulators.hpp>
#include <boost/accumulators/statistics/stats.hpp>
#include <boost/accumulators/statistics/mean.hpp>
#include <boost/accumulators/statistics/max.hpp>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iostream>

namespace acc = boost::accumulators;
using namespace ls;

static double quantile(std::vector<float>& v, double q) {
    if (v.empty()) return std::numeric_limits<double>::quiet_NaN();
    const auto i = static_cast<std::ptrdiff_t>(q * static_cast<double>(v.size() - 1));
    std::nth_element(v.begin(), v.begin() + i, v.end());
    return v[static_cast<std::size_t>(i)];
}
struct Errors {
    std::vector<float> abs;
    acc::accumulator_set<double, acc::stats<acc::tag::mean>> bias;
    void add(double e) { abs.push_back(static_cast<float>(std::abs(e))); bias(e); }
};
// Steady: over 10 minutes the reported speed moves at most 0.5 kn and the course at most 5 degrees.
static bool steady(std::span<const Fix> w, const Fix& ref) {
    double lo = 1e9, hi = -1e9;
    for (const auto& f : w) {
        if (std::isnan(f.sog) || std::isnan(f.cog)) return false;
        lo = std::min<double>(lo, f.sog); hi = std::max<double>(hi, f.sog);
        if (std::abs(std::remainder(f.cog - ref.cog, 360.0)) > 5) return false;
    }
    return hi - lo <= 0.5;
}

int main(int argc, char** argv) {
    if (argc != 3) { std::cerr << "usage: linear_speed <day.csv> <results dir>\n"; return 2; }
    const std::string out = argv[2];
    Counts c;
    const Fleet fleet = read_day(argv[1], c);
    std::printf("[input]\nrows %ld\nclass_a %ld\nbad_time %ld\nbad_position %ld\nsame_second %ld\n"
                "same_second_other_position %ld\nimpossible_jumps %ld\nkept %ld\nvessels %ld\ntrack_breaks %ld\n",
                c.rows, c.class_a, c.bad_time, c.bad_position, c.same_second, c.conflicting, c.jumps, c.kept, c.vessels, c.breaks);

    // 1. two consecutive fixes, by the time between them
    {
        constexpr int top = 30;
        std::vector<Errors> by_dt(top + 1);
        std::vector<long> unmoved(top + 1, 0);   // a ship under way that reports the very same position
        for (const auto& [id, tr] : fleet)
            for (std::size_t i = 1; i < tr.fixes.size(); ++i) {
                const Fix& a = tr.fixes[i - 1]; const Fix& b = tr.fixes[i];
                const double dt = b.t - a.t;
                if (dt > top || !(a.sog >= 3) || !(b.sog >= 3)) continue;
                unmoved[static_cast<int>(dt)] += a.lat == b.lat && a.lon == b.lon;
                by_dt[static_cast<int>(dt)].add((distance(a, b) / Seconds{dt}).knots() - 0.5 * (a.sog + b.sog));
            }
        std::ofstream csv(out + "/pairs.csv");
        csv << "dt_s,n,median_abs_kn,p95_abs_kn,mean_bias_kn,same_position_share\n";
        std::printf("\n[two consecutive fixes, error against reported SOG]\ndt_s n median_kn p95_kn bias_kn same_position_share\n");
        for (int d = 1; d <= top; ++d) {
            auto& e = by_dt[d];
            if (e.abs.size() < 100) continue;
            const double med = quantile(e.abs, 0.5), p95 = quantile(e.abs, 0.95), b = acc::mean(e.bias);
            const double same = static_cast<double>(unmoved[d]) / static_cast<double>(e.abs.size());
            std::printf("%d %zu %.3f %.3f %+.3f %.3f\n", d, e.abs.size(), med, p95, b, same);
            csv << d << ',' << e.abs.size() << ',' << med << ',' << p95 << ',' << b << ',' << same << '\n';
        }
    }

    // 2. centred windows, every width judged on the same instants
    {
        const std::vector<double> widths = {30, 60, 120, 300, 600, 1200};
        const char* name[] = {"chord", "path", "fitted"};
        std::vector<std::vector<Errors>> err[3];   // [0 steady, 1 manoeuvring, 2 all][width][estimator]
        long glitched = 0;   // 30 s windows where the polyline says 20 knots more than the chord
        std::vector<long> glitched_ships;
        for (auto& e : err) e.assign(widths.size(), std::vector<Errors>(3));
        std::vector<Errors> trailing(widths.size());
        std::vector<std::vector<float>> spans(widths.size());
        long instants[2] = {0, 0};
        for (const auto& [id, tr] : fleet) {
            const auto& t = tr.fixes;
            double next = 0;
            for (std::size_t k = 0; k < t.size(); ++k) {
                if (t[k].t < next || !(t[k].sog >= 3) || std::isnan(t[k].cog)) continue;
                std::vector<std::span<const Fix>> w;
                for (double width : widths) {
                    const auto s = centred(t, k, Seconds{width});
                    if (!s) break;
                    w.push_back(*s);
                }
                if (w.size() != widths.size()) continue;
                next = t[k].t + 300;   // one instant per vessel every five minutes at most
                const int kind = steady(w[4], t[k]) ? 0 : 1;
                ++instants[kind];
                for (std::size_t i = 0; i < widths.size(); ++i) {
                    spans[i].push_back(static_cast<float>(w[i].back().t - w[i].front().t));
                    const double e[3] = {chord_speed(w[i]).knots() - t[k].sog, path_speed(w[i]).knots() - t[k].sog,
                                         fitted_speed(w[i]).knots() - t[k].sog};
                    for (int m = 0; m < 3; ++m) { err[kind][i][m].add(e[m]); err[2][i][m].add(e[m]); }
                    if (i == 0 && e[1] - e[0] > 20) { ++glitched; glitched_ships.push_back(id); }
                    // a live monitor ends its window at the instant it is asked about
                    const auto back = trailing_window(t, k, Seconds{widths[i]});
                    if (back) trailing[i].add(chord_speed(*back).knots() - t[k].sog);
                }
            }
        }
        std::ofstream csv(out + "/windows.csv");
        csv << "state,width_s,estimator,n,median_abs_kn,p95_abs_kn,mean_bias_kn\n";
        std::printf("\n[centred windows, error against SOG at the centre]\ninstants steady %ld manoeuvring %ld\n"
                    "state width_s estimator median_kn p95_kn bias_kn\n", instants[0], instants[1]);
        for (int kind = 0; kind < 3; ++kind)
            for (std::size_t i = 0; i < widths.size(); ++i)
                for (int m = 0; m < 3; ++m) {
                    auto& e = err[kind][i][m];
                    const double med = quantile(e.abs, 0.5), p95 = quantile(e.abs, 0.95), b = acc::mean(e.bias);
                    const char* s = kind == 0 ? "steady" : kind == 1 ? "manoeuvring" : "all";
                    std::printf("%s %.0f %s %.3f %.3f %+.3f\n", s, widths[i], name[m], med, p95, b);
                    csv << s << ',' << widths[i] << ',' << name[m] << ',' << e.abs.size() << ',' << med << ',' << p95 << ',' << b << '\n';
                }
        std::sort(glitched_ships.begin(), glitched_ships.end());
        glitched_ships.erase(std::unique(glitched_ships.begin(), glitched_ships.end()), glitched_ships.end());
        std::printf("\npolyline_over_chord_by_20kn_at_30s %ld vessels %zu\n", glitched, glitched_ships.size());
        std::printf("\nwidth_s median_covered_s\n");
        for (std::size_t i = 0; i < widths.size(); ++i) std::printf("%.0f %.0f\n", widths[i], quantile(spans[i], 0.5));
        std::printf("\n[trailing window (past only) against SOG now]\nwidth_s n median_kn p95_kn\n");
        std::ofstream tcsv(out + "/trailing.csv");
        tcsv << "width_s,n,median_abs_kn,p95_abs_kn\n";
        for (std::size_t i = 0; i < widths.size(); ++i) {
            const double med = quantile(trailing[i].abs, 0.5), p95 = quantile(trailing[i].abs, 0.95);
            std::printf("%.0f %zu %.3f %.3f\n", widths[i], trailing[i].abs.size(), med, p95);
            tcsv << widths[i] << ',' << trailing[i].abs.size() << ',' << med << ',' << p95 << '\n';
        }
    }

    // 3. signature plot: the distance travelled depends on how often you look
    {
        const std::vector<double> taus = {1, 10, 30, 60, 120, 300, 600, 1800};
        std::vector<double> dist(taus.size(), 0), ref(taus.size(), 0);
        std::vector<std::vector<float>> still(taus.size());   // moored: apparent metres per hour
        long legs = 0, still_legs = 0;
        for (const auto& [id, tr] : fleet) {
            const auto& t = tr.fixes;
            std::size_t a = 0;
            for (std::size_t i = 1; i <= t.size(); ++i) {
                if (i < t.size() && t[i].t - t[i - 1].t <= max_gap_s && t[i].t - t[a].t <= 3600) continue;
                const std::span<const Fix> leg(t.data() + a, i - a);   // about one hour without silence
                a = i;
                if (leg.size() < 2 || leg.back().t - leg.front().t < 3500) continue;
                const auto sog = mean_reported(leg);
                if (!sog) continue;
                double max_sog = 0;
                for (const auto& f : leg) max_sog = std::max<double>(max_sog, f.sog);
                const bool moored = max_sog <= 0.3, moving = sog->knots() >= 3;
                if (!moored && !moving) continue;
                (moored ? still_legs : legs) += 1;
                const double dur = leg.back().t - leg.front().t;
                for (std::size_t j = 0; j < taus.size(); ++j) {
                    double s = 0; const Fix* last = &leg.front();
                    for (const auto& f : leg)
                        if (f.t - last->t >= taus[j] || &f == &leg.back()) { s += distance(*last, f).v; last = &f; }
                    if (moored) still[j].push_back(static_cast<float>(s / dur * 3600));
                    else { dist[j] += s; ref[j] += sog->mps * dur; }
                }
            }
        }
        std::ofstream csv(out + "/signature.csv");
        csv << "tau_s,moving_ratio,moored_median_m_per_h,moored_p95_m_per_h\n";
        std::printf("\n[signature, legs of one hour]\nmoving_legs %ld moored_legs %ld\ntau_s chords_over_sog_distance moored_median_m_per_h moored_p95_m_per_h\n", legs, still_legs);
        for (std::size_t j = 0; j < taus.size(); ++j) {
            const double r = dist[j] / ref[j], med = quantile(still[j], 0.5), p95 = quantile(still[j], 0.95);
            std::printf("%.0f %.5f %.1f %.1f\n", taus[j], r, med, p95);
            csv << taus[j] << ',' << r << ',' << med << ',' << p95 << '\n';
        }
    }

    // 4. a turning hull: bow and stern do not have the same linear speed
    {
        double best = 0, len = 0, sog = 0;
        std::vector<float> rates;
        for (const auto& [id, tr] : fleet) {
            if (tr.length_m < 200) continue;
            const auto& t = tr.fixes;
            double next = 0;
            for (std::size_t k = 0; k < t.size(); ++k) {
                if (t[k].t < next || !(t[k].sog >= 5)) continue;
                const auto w = centred(t, k, Seconds{60});
                if (!w || std::isnan(w->front().cog) || std::isnan(w->back().cog)) continue;
                next = t[k].t + 60;
                const double rate = std::abs(std::remainder(w->back().cog - w->front().cog, 360.0)) /
                                    (w->back().t - w->front().t) * 60;
                if (rate > 120) continue;   // a course that flips is an error, not a turn
                rates.push_back(static_cast<float>(rate));
                if (rate > best) { best = rate; len = tr.length_m; sog = t[k].sog; }
            }
        }
        const double q99 = quantile(rates, 0.99);
        std::printf("\n[turning, ships of 200 m or more, course change over 60 s]\nwindows %zu\np99_deg_per_min %.1f\n"
                    "p99_bow_stern_kn_at_200m %.2f\nmax_deg_per_min %.1f length_m %.0f sog_kn %.1f bow_stern_kn %.2f\n",
                    rates.size(), q99, rotation_speed(q99, Metres{200}).knots(), best, len, sog,
                    rotation_speed(best, Metres{len}).knots());
    }

    // 5. distance formulas on the same pairs
    {
        const bg::strategy::distance::vincenty<bg::srs::spheroid<double>> vincenty;
        const bg::strategy::distance::haversine<double> sphere(6371008.8);
        acc::accumulator_set<double, acc::stats<acc::tag::max>> andoyer_err, sphere_err;
        long n = 0, i = 0;
        for (const auto& [id, tr] : fleet)
            for (std::size_t k = 1; k < tr.fixes.size(); ++k) {
                const Fix& a = tr.fixes[k - 1]; const Fix& b = tr.fixes[k];
                if (++i % 500 || !(a.sog >= 3)) continue;
                const GeoPoint p(a.lon, a.lat), q(b.lon, b.lat);
                const double v = bg::distance(p, q, vincenty);
                if (v < 20) continue;
                andoyer_err(std::abs(distance(a, b).v - v) / v);
                sphere_err(std::abs(bg::distance(p, q, sphere) - v) / v);
                ++n;
            }
        std::printf("\n[distance formulas against Vincenty]\npairs %ld\nandoyer_max_relative %.2e\nsphere_max_relative %.2e\n",
                    n, acc::max(andoyer_err), acc::max(sphere_err));
    }

    // figure data: the cargo or tanker 40 minutes with the largest turn while under way, without identity
    {
        std::span<const Fix> pick; double best = 0;
        for (const auto& [id, tr] : fleet) {
            if ((tr.type != "Cargo" && tr.type != "Tanker") || tr.length_m < 100) continue;
            const auto& t = tr.fixes;
            for (std::size_t a = 0; a < t.size(); a += 200) {
                std::size_t b = a; double heading = 0, lo = 0, hi = 0, slow = 99; bool ok = true;
                while (ok && b + 1 < t.size() && t[b + 1].t - t[a].t <= 2400) {
                    ok = t[b + 1].t - t[b].t <= 30 && !std::isnan(t[b + 1].sog) && !std::isnan(t[b + 1].cog) && !std::isnan(t[b].cog);
                    if (ok) {  // signed sum: course jitter cancels, a real turn does not
                        heading += std::remainder(t[b + 1].cog - t[b].cog, 360.0);
                        lo = std::min(lo, heading); hi = std::max(hi, heading);
                    }
                    slow = std::min<double>(slow, t[b + 1].sog);
                    ++b;
                }
                if (ok && slow >= 7 && t[b].t - t[a].t >= 2300 && hi - lo > best && hi - lo < 200) {
                    best = hi - lo; pick = std::span(t).subspan(a, b - a + 1);
                }
            }
        }
        std::ofstream csv(out + "/track.csv");
        csv << "t_s,east_m,north_m,sog_kn,speed30_kn,speed120_kn,speed600_kn\n";
        for (std::size_t k = 0; k < pick.size(); ++k) {
            const Fix& f = pick[k];
            csv << f.t - pick[0].t << ',' << (f.lon < pick[0].lon ? -1 : 1) * distance({0, pick[0].lon, f.lat, 0, 0}, f).v << ','
                << (f.lat < pick[0].lat ? -1 : 1) * distance({0, f.lon, pick[0].lat, 0, 0}, f).v << ',' << f.sog;
            for (double width : {30.0, 120.0, 600.0}) {
                const auto w = centred(pick, k, Seconds{width});
                csv << ',';
                if (w) csv << chord_speed(*w).knots();
            }
            csv << '\n';
        }
        std::printf("\n[figure track]\nfixes %zu course_range_deg %.0f\n", pick.size(), best);
    }

    // 6. live monitor throughput
    {
        long pushed = 0, answers = 0;
        const auto start = std::chrono::steady_clock::now();
        for (const auto& [id, tr] : fleet) {
            TrailingMonitor m(Seconds{120});
            for (const auto& f : tr.fixes) { answers += m.push(f).has_value(); ++pushed; }
        }
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        std::printf("\n[monitor, 120 s]\nfixes %ld\nanswers %ld\n", pushed, answers);
        std::printf("throughput_million_fixes_per_s_one_core %.1f\n", pushed / s / 1e6);

        // what the class itself answers, sampled like the study (3 knots or more, one answer per track per 5 minutes)
        // but without asking for 20 minutes of usable data around the instant
        Errors live;
        for (const auto& [id, tr] : fleet) {
            TrailingMonitor m(Seconds{120});
            double next = 0;
            for (const auto& f : tr.fixes) {
                const auto r = m.push(f);
                if (!r || f.t < next || !(f.sog >= 3)) continue;
                next = f.t + 300;
                live.add(r->speed.knots() - f.sog);
            }
        }
        std::printf("monitor_as_run_120s n %zu median_kn %.3f p95_kn %.3f\n", live.abs.size(),
                    quantile(live.abs, 0.5), quantile(live.abs, 0.95));
    }
}
