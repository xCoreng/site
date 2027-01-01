// Measurements quoted in the article. Median of 9 runs. g++ -std=c++23 -O2 -DNDEBUG
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <flat_map>
#include <list>
#include <map>
#include <numeric>
#include <print>
#include <random>
#include <string>
#include <unordered_map>
#include <vector>

static volatile std::int64_t sink;

template <class F>
double median_ms(F&& f) {
    std::vector<double> t;
    for (int r = 0; r < 9; ++r) {
        auto a = std::chrono::steady_clock::now();
        f();
        auto b = std::chrono::steady_clock::now();
        t.push_back(std::chrono::duration<double, std::milli>(b - a).count());
    }
    std::ranges::nth_element(t, t.begin() + 4);
    return t[4];
}

struct BadHash { std::size_t operator()(int) const { return 0; } };

int main() {
    std::mt19937 gen(2027);

    // 1. Traversal: contiguous against linked
    constexpr int n = 1'000'000;
    std::vector<int> v(n);
    std::iota(v.begin(), v.end(), 0);
    std::list<int> l(v.begin(), v.end());
    // shuffle node order in memory by sorting on a random key
    std::vector<std::uint32_t> key(n);
    for (auto& k : key) k = gen();
    l.sort([&](int a, int b) { return key[a] < key[b]; });
    std::println("traverse_vector_ms {:.3f}", median_ms([&] { sink = std::reduce(v.begin(), v.end(), std::int64_t{0}); }));
    std::println("traverse_list_ms {:.3f}", median_ms([&] { sink = std::accumulate(l.begin(), l.end(), std::int64_t{0}); }));

    // 2. Lookup and insertion: std::map against std::flat_map
    for (int levels : {64, 1024, 100'000}) {
        std::vector<int> keys(levels);
        std::iota(keys.begin(), keys.end(), 0);
        std::ranges::shuffle(keys, gen);
        std::map<int, int> m;
        std::flat_map<int, int> f;
        for (int k : keys) { m[k] = k; f[k] = k; }
        std::vector<int> probe(1'000'000);
        std::uniform_int_distribution<int> d(0, levels - 1);
        for (auto& p : probe) p = d(gen);
        auto look = [&](auto& c) { return [&] { std::int64_t s = 0; for (int p : probe) s += c.find(p)->second; sink = s; }; };
        std::println("levels {} map_lookup_ns {:.1f} flat_lookup_ns {:.1f}", levels, median_ms(look(m)), median_ms(look(f)));
        const int cycles = levels > 10'000 ? 2'000 : 200'000;
        // every run takes a fresh slice of keys, so no run finds its tree paths already cached
        auto churn = [&](auto& c) { return [&, next = std::size_t{0}]() mutable { for (int i = 0; i < cycles; ++i) { int k = probe[next++ % probe.size()]; c.erase(k); c[k] = k; } }; };
        std::println("levels {} map_churn_ns {:.1f} flat_churn_ns {:.1f}", levels,
                     median_ms(churn(m)) * 1e6 / cycles, median_ms(churn(f)) * 1e6 / cycles);
    }

    // 3. Hash quality: same keys, good hash against constant hash
    std::unordered_map<int, int> good;
    std::unordered_map<int, int, BadHash> bad;
    for (int i = 0; i < 10'000; ++i) { good[i] = i; bad[i] = i; }
    auto look10k = [](auto& c) { return [&] { std::int64_t s = 0; for (int i = 0; i < 10'000; ++i) s += c.find(i)->second; sink = s; }; };
    std::println("hash_good_ns {:.1f} hash_constant_ns {:.1f}",
                 median_ms(look10k(good)) * 100, median_ms(look10k(bad)) * 100);

    // 4. Percentile: full sort against selection
    std::vector<int> base(1'000'000);
    for (auto& x : base) x = int(gen() >> 1);
    std::println("copy_sort_ms {:.2f}", median_ms([&] { auto c = base; std::ranges::sort(c); sink = c[989'999]; }));
    std::println("copy_nth_ms {:.2f}", median_ms([&] { auto c = base; std::ranges::nth_element(c, c.begin() + 989'999); sink = c[989'999]; }));
}
