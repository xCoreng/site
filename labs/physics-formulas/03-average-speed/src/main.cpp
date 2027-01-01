// Every number quoted in the article comes from results/output.txt, written by this program.
#include "road.hpp"
#include "sim.hpp"
#include <boost/date_time/local_time/local_time.hpp>
#include <fstream>
#include <iterator>
#include <sstream>
#include <unordered_set>

using namespace sim;

struct Tally { int flagged = 0, wrong = 0, missed = 0, undecided = 0; double lowest_wrong = 1e9, highest_missed = 0; };

int main(int argc, char** argv) {
    const std::string dir = argc > 1 ? argv[1] : ".";
    std::FILE* out = std::fopen((dir + "/output.txt").c_str(), "w");
    if (!out) { std::perror("output.txt"); return 1; }

    // [1] distance
    const road::Line centre = road::trace(0.0), inner = road::trace(1.8, true), left = road::trace(1.8),
                     right = road::trace(-1.8);
    const double d_c = road::length(centre), d_in = road::length(inner), d_ch = road::chord(centre);
    const double d_l = road::length(left), d_r = road::length(right);
    std::fprintf(out, "[1] One section, several distances (two lanes of 3.6 m, curve radius %.0f m)\n", road::curve_radius);
    std::fprintf(out, "  straight line between the gantries   %9.1f m\n", d_ch);
    std::fprintf(out, "  centre line of the carriageway       %9.1f m\n", d_c);
    std::fprintf(out, "  left lane all the way                %9.1f m\n", d_l);
    std::fprintf(out, "  right lane all the way               %9.1f m\n", d_r);
    std::fprintf(out, "  inner lane in every curve (shortest) %9.1f m\n", d_in);
    const double t100 = d_c / (100.0 / 3.6);
    std::fprintf(out, "  a car at exactly 100 km/h on the centre line takes %.3f s; its speed computed with\n", t100);
    for (auto [label, d] : {std::pair{"straight line", d_ch}, {"shortest path", d_in}, {"centre line", d_c},
                            {"centre + 1 %", d_c * 1.01}})
        std::fprintf(out, "    %-14s %8.2f km/h\n", label, d / t100 * 3.6);
    std::ofstream geo(dir + "/road.csv");
    geo << "x_m,y_m\n";
    for (const auto& p : centre) geo << road::bg::get<0>(p) << ',' << road::bg::get<1>(p) << '\n';

    // [2] what the mean hides
    std::fprintf(out, "[2] Two halves of 5 km\n");
    for (auto [a, b] : {std::pair{130.0, 80.0}, {150.0, 75.0}, {100.0, 100.0}}) {
        const Leg legs[] = {{metres(5000), from_kmh(a)}, {metres(5000), from_kmh(b)}};
        std::fprintf(out, "  %3.0f then %3.0f km/h: arithmetic mean %6.2f, average speed %6.2f km/h, "
                          "time above 100 km/h %5.1f s\n",
                     a, b, (a + b) / 2, kmh(average_over(std::begin(legs), std::end(legs))),
                     a > 100 ? 5000 / (a / 3.6) : 0.0);
    }

    // [3] time mean and space mean speed of the same traffic
    {
        const auto cars = traffic(3, 20000, {d_in, d_in});
        double at = 0, as = 0, as2 = 0, hs = 0;
        for (const auto& c : cars) { at += c.average(); hs += 1.0 / c.average(); }
        at /= cars.size();
        as = cars.size() / hs;                                  // space mean: harmonic mean of spot speeds
        double w = 0;
        for (const auto& c : cars) { w += 1.0 / c.average(); as2 += (c.average() - as) * (c.average() - as) / c.average(); }
        const double var = as2 / w;                             // variance weighted by time on the road
        std::fprintf(out, "[3] 20000 constant-speed cars: time mean %.3f km/h, space mean %.3f km/h,\n"
                          "    space mean + variance / space mean = %.3f km/h (Wardrop)\n",
                     at * 3.6, as * 3.6, (as + var / as) * 3.6);
    }

    // [4] how long a section must be for a given clock error
    std::fprintf(out, "[4] Relative error of speed at 100 km/h when the measured time is short by e\n");
    std::fprintf(out, "    length     t        e=10 ms   e=100 ms  e=1 s\n");
    for (double d : {200.0, 1000.0, 5000.0, 10000.0}) {
        const double t = d / (100.0 / 3.6);
        std::fprintf(out, "  %6.0f m %7.1f s", d, t);
        for (double e : {0.01, 0.1, 1.0}) std::fprintf(out, "  %7.3f %%", e / (t - e) * 100.0);
        std::fprintf(out, "\n");
    }

    // [5] a simulated morning: 20000 vehicles, limit 100 km/h
    const double limit = 100.0, survey = 0.001 * d_in;          // 0.1 % of the section, teaching value
    const auto cars = traffic(20270101, 20000, {d_in, std::max(d_l, d_r)});
    std::fprintf(out, "[5] %zu vehicles, limit %.0f km/h, section %.1f m; clocks off by up to 40 ms, bound 50 ms\n",
                 cars.size(), limit, d_in);
    int truly_over = 0;
    for (const auto& c : cars) truly_over += c.average() * 3.6 > limit;
    std::fprintf(out, "  vehicles whose true average is above the limit: %d\n", truly_over);

    auto run = [&](double distance, double bound_d, double offset2, bool monitor, double margin) {
        Section s{metres(distance), metres(bound_d), from_kmh(limit), from_kmh(margin), from_kmh(250), seconds(3600)};
        std::mt19937 rng(7);
        std::uniform_real_distribution<double> jitter(-0.01, 0.01);
        struct Ev { double at; bool in; const Vehicle* v; };
        std::vector<Ev> ev;
        for (const auto& c : cars) { ev.push_back({c.enter, true, &c}); ev.push_back({c.enter + c.travel, false, &c}); }
        std::sort(ev.begin(), ev.end(), [](const Ev& a, const Ev& b) { return a.at < b.at; });
        Matcher m(s);
        Tally tally;
        for (const auto& e : ev) {
            const double off = (e.in ? 0.030 : offset2) + jitter(rng);
            const Passage p{e.v->plate, stamp(e.at + off), seconds(0.050),
                            !monitor || std::abs(off) <= 0.050};
            const bool over = e.v->average() * 3.6 > limit;
            if (e.in) { m.entry(p); continue; }
            const auto r = m.exit(p);
            const double truth = e.v->average() * 3.6;
            if (r.verdict == Verdict::review_candidate) {
                ++tally.flagged;
                if (!over) { ++tally.wrong; tally.lowest_wrong = std::min(tally.lowest_wrong, truth); }
            }
            else if (r.verdict != Verdict::within_limit) ++tally.undecided;
            if (r.verdict != Verdict::review_candidate && over) { ++tally.missed; tally.highest_missed = std::max(tally.highest_missed, truth); }
        }
        return tally;
    };
    auto row = [&](const char* label, Tally t) {
        std::fprintf(out, "  %-52s flagged %5d  within limit in truth %4d  over and not flagged %5d  undecided %5d\n",
                     label, t.flagged, t.wrong, t.missed, t.undecided);
    };
    row("A naive: centre line, no bounds, clocks healthy", run(d_c, 0, -0.030, false, 0));
    row("B naive: centre + 1 % map distance", run(d_c * 1.01, 0, -0.030, false, 0));
    row("C bounds: shortest path, no margin", run(d_in, survey, -0.030, true, 0));
    row("D bounds + 7 km/h margin", run(d_in, survey, -0.030, true, 7));
    row("E exit clock 4 s slow, check switched off", run(d_in, survey, -4.0, false, 0));
    row("F exit clock 4 s slow, check switched on", run(d_in, survey, -4.0, true, 0));
    std::fprintf(out, "  A: lowest true average among the wrong flags %.3f km/h; C: highest among the missed %.3f km/h\n",
                 run(d_c, 0, -0.030, false, 0).lowest_wrong, run(d_in, survey, -0.030, true, 0).highest_missed);
    std::fprintf(out, "  C without the survey deduction (the simulated survey has no error): missed %d, wrong %d\n",
                 run(d_in, 0, -0.030, true, 0).missed, run(d_in, 0, -0.030, true, 0).wrong);

    // [6] plate reader errors, fed in time order: the real Matcher against a one-character tolerance
    std::fprintf(out, "[6] %zu vehicles, 2 %% of reads with one wrong character, 1 %% of entries not read, in time order\n",
                 cars.size());
    for (int prefixes : {0, 40}) {                       // 0: every plate drawn from the whole pattern
        std::mt19937 rng(11);
        std::uniform_real_distribution<double> u(0, 1);
        std::vector<std::string> ins, outs;
        std::unordered_set<std::string> used;
        std::vector<std::string> pre;
        for (int i = 0; i < prefixes; ++i) pre.push_back(plate(rng).substr(0, 3));
        auto read = [&](std::string p) {                 // another letter for a letter, digit for a digit
            if (u(rng) >= 0.02) return p;
            const int i = static_cast<int>(u(rng) * 7);
            const bool digit = p[i] >= '0' && p[i] <= '9';
            const int base = digit ? '0' : 'A', size = digit ? 10 : 26;
            p[i] = static_cast<char>(base + (p[i] - base + 1 + static_cast<int>(u(rng) * (size - 1))) % size);
            return p;
        };
        for (const auto& c : cars) {
            std::string p = c.plate;
            if (prefixes) do { p = pre[static_cast<std::size_t>(u(rng) * prefixes)] + plate(rng).substr(3); } while (used.count(p));
            used.insert(p);
            ins.push_back(u(rng) < 0.01 ? std::string() : read(p));
            outs.push_back(read(p));
        }
        struct Ev { double at; bool in; std::size_t car; };
        std::vector<Ev> ev;
        for (std::size_t i = 0; i < cars.size(); ++i) {
            if (!ins[i].empty()) ev.push_back({cars[i].enter, true, i});
            ev.push_back({cars[i].enter + cars[i].travel, false, i});
        }
        std::sort(ev.begin(), ev.end(), [](const Ev& a, const Ev& b) { return a.at < b.at; });

        // exact: the Matcher itself, with a limit low enough that every pair returns its duration
        Section s{metres(d_in), metres(0), from_kmh(1), from_kmh(0), from_kmh(1000), seconds(3600)};
        Matcher m(s);
        int right = 0, wrong = 0, none = 0, amb = 0;
        // tolerant: open entries only, removed when used or after one hour; exact first, then one character off
        std::unordered_map<std::string, std::size_t> open;
        std::unordered_set<std::string> twice;
        int r2 = 0, w2 = 0, n2 = 0, a2 = 0;
        for (const auto& e : ev) {
            const std::string& p = e.in ? ins[e.car] : outs[e.car];
            const Passage pass{p, stamp(e.at), seconds(0.0), true};
            if (e.in) {
                m.entry(pass);
                if (!open.emplace(p, e.car).second) twice.insert(p);
                continue;
            }
            const auto r = m.exit(pass);
            if (r.verdict == Verdict::no_entry) ++none;
            else if (r.verdict == Verdict::ambiguous) ++amb;
            else {
                const double own = static_cast<double>((stamp(e.at) - stamp(cars[e.car].enter)).total_microseconds()) * 1e-6;
                (r.speed && std::abs(r.speed->t.value() - own) < 1e-9 ? right : wrong)++;
            }
            std::vector<std::string> found;
            const auto fresh = [&](const std::string& key) {
                const auto it = open.find(key);
                return it != open.end() && e.at - cars[it->second].enter <= 3600;
            };
            if (fresh(p)) found.push_back(p);
            else
                for (int k = 0; k < 7; ++k) {
                    const bool digit = p[k] >= '0' && p[k] <= '9';
                    for (char c = digit ? '0' : 'A'; c <= (digit ? '9' : 'Z'); ++c) {
                        std::string q = p; q[k] = c;
                        if (c != p[k] && fresh(q)) found.push_back(q);
                    }
                }
            if (found.empty()) ++n2;
            else if (found.size() > 1 || twice.count(found[0])) { ++a2; if (found.size() == 1) { open.erase(found[0]); twice.erase(found[0]); } }
            else { (open[found[0]] == e.car ? r2 : w2)++; open.erase(found[0]); }
        }
        std::fprintf(out, "  plates %s\n", prefixes ? "concentrated in 40 three-letter series:" : "drawn from the whole pattern:");
        std::fprintf(out, "    exact match (Matcher)   right pairs %5d  wrong pairs %4d  no entry  %4d  ambiguous %4d\n",
                     right, wrong, none, amb);
        std::fprintf(out, "    one-character tolerance right pairs %5d  wrong pairs %4d  unmatched %4d  ambiguous %4d\n",
                     r2, w2, n2, a2);
    }

    // [7] clocks on the wall
    {
        using namespace boost::local_time;
        const time_zone_ptr london(new posix_time_zone("GMT+00BST+01,M3.5.0/01,M10.5.0/02"));
        const auto in_utc = *parse_utc("2027-10-31T00:58:00.000Z"), out_utc = *parse_utc("2027-10-31T01:04:00.000Z");
        const local_date_time in(in_utc, london), ex(out_utc, london);
        std::ostringstream a, b;
        a << in.local_time().time_of_day();
        b << ex.local_time().time_of_day();
        std::fprintf(out, "[7] Clocks going back, London, 31 October 2027: entry %s local, exit %s local\n",
                     a.str().c_str(), b.str().c_str());
        std::fprintf(out, "  local subtraction %ld s, UTC subtraction %ld s\n",
                     static_cast<long>((ex.local_time() - in.local_time()).total_seconds()),
                     static_cast<long>((out_utc - in_utc).total_seconds()));
        const auto a1 = *parse_utc("2016-12-31T23:59:50.000Z"), a2 = *parse_utc("2017-01-01T00:00:10.000Z");
        std::fprintf(out, "  leap second of 31 December 2016: UTC labels differ by %ld s, elapsed time was 21 s\n",
                     static_cast<long>((a2 - a1).total_seconds()));
    }
    std::fclose(out);
    return 0;
}
