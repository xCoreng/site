// Every number quoted in the article comes from results/output.txt, written by this program.
#include "sim.hpp"
#include <algorithm>
#include <cstdio>
#include <fstream>

using namespace sim;

struct Trips { double worst[3] = {0, 0, 0}, drift = 0; int over[3] = {0, 0, 0}; };

static Trips run_trips(const Landings& floors, unsigned seed, std::ofstream* csv) {
    std::mt19937 rng(seed);
    std::uniform_int_distribution<int> pick(0, static_cast<int>(floors.all().size()) - 1);
    std::uniform_real_distribution<double> load(0, 1000), stop(-0.003, 0.003);
    Trips r;
    int here = 2;
    for (int n = 1; n <= 1000; ++n) {
        int to = pick(rng);
        while (to == here) to = pick(rng);
        const double travel = (floors.all()[to].x - floors.all()[here].x).value();
        here = to;
        const double m = load(rng), creep = -0.0005 * std::abs(travel) * (m - 500) / 500;
        r.drift += creep;                                   // never corrected
        const double e[3] = {r.drift + stop(rng), creep + stop(rng),     // marks: reset at each landing
                             std::llround(stop(rng) / tape_step) * tape_step};
        for (int k = 0; k < 3; ++k) {
            r.worst[k] = std::max(r.worst[k], std::abs(e[k]));
            r.over[k] += std::abs(e[k]) > stopping_accuracy;
        }
        if (csv) *csv << n << ',' << e[0] * 1000 << ',' << e[1] * 1000 << ',' << e[2] * 1000 << '\n';
    }
    return r;
}

int main(int argc, char** argv) {
    const std::string dir = argc > 1 ? argv[1] : ".";
    std::FILE* out = std::fopen((dir + "/output.txt").c_str(), "w");
    if (!out) { std::perror("output.txt"); return 1; }
    const auto floors = building();

    std::fprintf(out, "[1] One car, three origins (dx does not move)\n");
    const Position x1 = floors.all()[0].x, x2 = floors.all()[9].x;    // B2 and floor 6
    for (auto [label, x0] : {std::pair{"ground floor", 0.0}, {"lowest landing", -6.8}, {"top of shaft", 56.0}}) {
        const Position a = at((x1 - at(x0)).value()), b = at((x2 - at(x0)).value());
        std::fprintf(out, "  origin %-15s x1 = %8.3f m  x2 = %8.3f m  dx = %7.3f m\n",
                     label, a.value(), b.value(), (b - a).value());
    }

    std::fprintf(out, "[2] 16 bit motor encoder counter, %.4f mm per count, one wrap = %.2f m\n",
                 sheave_step * 1000, 65536 * sheave_step);
    for (double moved : {3.2, -3.2, 9.9, 10.2, -10.2}) {
        const std::uint32_t before = 60000;
        const auto counts = std::llround(moved / sheave_step);
        const std::uint32_t now = static_cast<std::uint32_t>(before + counts) & 0xFFFF;
        const double naive = (static_cast<double>(now) - before) * sheave_step;
        const double good = counter_delta(now, before, 16) * sheave_step;
        std::fprintf(out, "  true %6.2f m  plain subtraction %7.2f m  modular signed %7.2f m\n", moved, naive, good);
    }
    std::fprintf(out, "  half range = %.2f m, which the car covers in %.2f s at 2.5 m/s\n",
                 32768 * sheave_step, 32768 * sheave_step / 2.5);

    std::fprintf(out, "[3] 1000 trips: motor encoder against car side tape (creep up to 0.05 %% of travel, "
                      "proportional to load imbalance)\n");
    std::ofstream trips(dir + "/trips.csv");
    trips << "trip,motor_only_mm,motor_with_landing_marks_mm,tape_mm\n";
    const Trips one = run_trips(floors, 20261231, &trips);
    const char* who[] = {"motor encoder only", "motor encoder + landing marks", "car side absolute tape"};
    for (int k = 0; k < 3; ++k)
        std::fprintf(out, "  %-30s worst stop %6.1f mm  stops beyond 10 mm: %4d of 1000\n",
                     who[k], one.worst[k] * 1000, one.over[k]);
    std::fprintf(out, "  accumulated creep after 1000 trips: %.1f mm\n", one.drift * 1000);
    std::vector<double> w;
    for (unsigned seed = 1; seed <= 1000; ++seed) w.push_back(run_trips(floors, seed, nullptr).worst[0] * 1000);
    std::sort(w.begin(), w.end());
    std::fprintf(out, "  motor encoder only, worst stop over 1000 seeds: 5th %.0f mm, median %.0f mm, 95th %.0f mm\n",
                 w[50], (w[499] + w[500]) / 2, w[949]);
    std::fprintf(out, "  the tape column is by assumption: stopping noise of +/-3 mm and 0.5 mm quantisation only\n");

    std::fprintf(out, "[4] Rope stretch when load enters a car standing at a landing\n");
    std::ofstream rope(dir + "/stretch.csv");
    rope << "floor,x_m,rope_m,mm_250kg,mm_500kg,mm_1000kg\n";
    for (const auto& f : floors.all()) {
        const Delta L = rope_length(f.x);
        rope << f.label << ',' << f.x.value() << ',' << L.value();
        for (double kg : {250., 500., 1000.}) rope << ',' << rope_stretch(kg, L).value() * 1000;
        rope << '\n';
    }
    for (const char* label : {"B2", "G", "6", "13"})
        for (const auto& f : floors.all())
            if (f.label == label) {
                const Delta d = rope_stretch(1000, rope_length(f.x));
                const Position sensed = tape.position(count_at(f.x - d));
                const auto what = levelling(sensed, f.x);
                std::fprintf(out, "  floor %-3s rope %5.1f m  1000 kg: car sinks %5.1f mm  tape reads %6.1f mm  "
                             "motor encoder reads 0.0 mm  -> %s\n", label, rope_length(f.x).value(),
                             d.value() * 1000, (sensed - f.x).value() * 1000,
                             what == Levelling::relevel ? "re-level" : "within 20 mm");
            }

    for (const auto& f : floors.all())
        if (f.label == "6")
            std::fprintf(out, "  floor 6 after a stop already 10 mm low: %.1f mm with 1000 kg -> re-level\n",
                         10 + rope_stretch(1000, rope_length(f.x)).value() * 1000);

    std::fprintf(out, "[5] Power returns with the car 13.2 m up\n");
    const Position real = at(13.2);
    std::fprintf(out, "  incremental counter restarts at 0: x = %.1f m until a reference run\n", 0.0);
    {
        Tracker tr(tape);
        for (int i = 0; i <= 1000; ++i) {
            const double t = i * 0.001;
            tr.feed(t, encode({count_at(real), static_cast<std::uint8_t>(i & 63), false, false}));
            if (const auto p = tr.position(t)) {
                std::fprintf(out, "  absolute tape reader:              x = %.1f m after %.3f s at rest\n",
                             p->value(), t);
                break;
            }
        }
    }

    std::fprintf(out, "[6] CRC x^6+x+1 on the %u bit frame, every error pattern of 1 to 4 bits\n", frame_bits);
    const std::uint64_t good = encode({count_at(real), 7, false, false});
    for (int k = 1; k <= 4; ++k) {
        long total = 0, missed = 0;
        std::vector<int> idx(k);
        auto rec = [&](auto&& self, int depth, int from, std::uint64_t mask) -> void {
            if (depth == k) { ++total; missed += decode(good ^ mask).has_value(); return; }
            for (int b = from; b < static_cast<int>(frame_bits); ++b) self(self, depth + 1, b + 1, mask | (1ull << b));
        };
        rec(rec, 0, 0, 0);
        std::fprintf(out, "  %d bit errors: %6ld patterns, %4ld pass the CRC (%.2f %%)\n", k, total, missed,
                     100.0 * missed / total);
    }
    {
        std::mt19937_64 g(7);
        long pass = 0;
        for (int i = 0; i < 1000000; ++i) pass += decode(g() >> (64 - frame_bits)).has_value();
        std::fprintf(out, "  random words: %ld of 1000000 pass the CRC (%.2f %%)\n", pass, pass / 10000.0);
    }

    std::fprintf(out, "[7] Run from ground floor: 0.6 s at rest, then 2.5 m/s for 3.9 s, one frame per ms, faults\n");
    {
        Tracker tr(tape);
        std::ofstream run(dir + "/run.csv");
        run << "t_s,true_m,accepted_m,verdict\n";
        int seen[8] = {}, frames = 0;
        double worst_err = 0;
        std::uint64_t previous = 0;
        for (int i = 0; i <= 4500; ++i, ++frames) {
            const double t = i * 0.001, x = i < 600 ? 0.0 : 2.5 * (t - 0.6);
            Sample s{count_at(at(x)), static_cast<std::uint8_t>(i & 63), false, false};
            std::uint64_t f = encode(s);
            if (i == 1200) f ^= 1ull << 20;                                    // one bit on the cable
            if (i == 2000) f = previous;                                       // the same frame again
            if (i == 2700) { s.error = true; f = encode(s); }                  // reader reports an error
            if (i == 3500) { s.count += 4096; f = encode(s); }                 // good CRC, 2.048 m off
            previous = f;
            const Verdict v = tr.feed(t, f);
            ++seen[static_cast<int>(v)];
            const auto p = tr.position(t);
            if (p) worst_err = std::max(worst_err, std::abs((*p - at(x)).value()));
            run << t << ',' << x << ',' << (p ? p->value() : 0.0) << ',' << name(v) << '\n';
        }
        std::fprintf(out, "  frames %d\n", frames);
        for (int v = 0; v < 8; ++v) if (seen[v]) std::fprintf(out, "  %-18s %4d\n", name(static_cast<Verdict>(v)), seen[v]);
        std::fprintf(out, "  worst error of the reported position, isolated faults: %.2f mm\n", worst_err * 1000);
        std::fprintf(out, "  a position held for the full 50 ms is %.0f mm stale at 2.5 m/s, %.0f mm at 3 m/s\n",
                     2.5 * 50, 3.0 * 50);
    }

    std::fprintf(out, "[8] A reader that jumps and stays there (car at rest at x = 0, one frame per ms)\n");
    auto frame_at = [](int i, std::uint32_t c) { return encode({c, static_cast<std::uint8_t>(i & 63), false, false}); };
    auto settled = [&](Tracker& tr) {                 // 0.6 s at rest, returns the next frame index
        for (int i = 0; i <= 600; ++i) tr.feed(i * 0.001, frame_at(i, count_at(at(0))));
        return 601;
    };
    for (double jump : {0.100, 2.048}) {
        int i = 1;
        while (jump > 3.0 * i * 0.001 + 0.005) ++i;
        std::fprintf(out, "  allowance that grows with elapsed time accepts a %4.0f mm jump after %.3f s\n",
                     jump * 1000, i * 0.001);
    }
    {
        long largest = 0;
        int latched = 0, offsets = 0;
        for (long counts = 1; counts <= 10000; ++counts) {                  // 0.5 mm to 5 m
            Tracker tr(tape);
            int i = settled(tr);
            bool got = false;
            for (int k = 0; k < 60; ++k, ++i)
                got |= tr.feed(i * 0.001, frame_at(i, count_at(at(0)) + counts)) == Verdict::accepted;
            if (got) largest = counts;
            else { ++offsets; latched += !tr.valid(i * 0.001 - 0.001); }
        }
        std::fprintf(out, "  this tracker: largest persistent jump ever accepted %.1f mm; %d of %d larger ones latch 'lost'\n",
                     largest * tape_step * 1000, latched, offsets);
        Tracker tr(tape);
        int i = settled(tr), frames = 0;
        while (tr.feed(i * 0.001, frame_at(i, count_at(at(0)) + 4096)) == Verdict::jump) ++i, ++frames;
        std::fprintf(out, "  a 2048 mm jump latches on frame %d\n", frames);
        double drift = 0;
        for (long step = 1; step <= 20; ++step) {                           // false drift, counts per ms
            Tracker d(tape);
            int j = settled(d);
            bool all = true;
            for (int k = 1; k <= 1000; ++k, ++j)
                all &= d.feed(j * 0.001, frame_at(j, count_at(at(0)) + step * k)) == Verdict::accepted;
            if (all) drift = step * tape_step * 1000;
        }
        std::fprintf(out, "  largest false drift that passes for 1000 frames: %.1f mm per ms (%.1f m/s)\n", drift, drift);
    }

    std::fprintf(out, "[9] Tape free thermal expansion, 50 m, 16e-6 1/K, 20 K: %.1f mm\n", 50 * 16e-6 * 20 * 1000);
    std::fclose(out);
    std::puts("results written");
}
