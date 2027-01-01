// 20 nth_element and partial_sort: order only what you need
#include <algorithm>
#include <functional>
#include <print>
#include <random>
#include <vector>

int main() {
    std::vector<int> latency_ns(100'000);
    for (int i = 0; i < 100'000; ++i) latency_ns[i] = i + 1;
    std::mt19937 gen(42);
    std::shuffle(latency_ns.begin(), latency_ns.end(), gen);

    // Nearest-rank percentile: index ceil(p*n) - 1
    auto k = latency_ns.begin() + 99'000 - 1;
    std::ranges::nth_element(latency_ns, k);
    std::println("p99 {} ns", *k);

    std::ranges::partial_sort(latency_ns, latency_ns.begin() + 3, std::greater<>{});
    std::println("worst {} {} {}", latency_ns[0], latency_ns[1], latency_ns[2]);
}
