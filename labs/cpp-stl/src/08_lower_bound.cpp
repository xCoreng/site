// 08 lower_bound / upper_bound: binary search on a sorted range
#include <algorithm>
#include <print>
#include <vector>

int main() {
    std::vector<int> a = {1, 3, 3, 5, 8};
    auto lo = std::ranges::lower_bound(a, 3);
    auto hi = std::ranges::upper_bound(a, 3);
    std::println("lo {} hi {} count {}", lo - a.begin(), hi - a.begin(), hi - lo);

    // Probe count for 2^20 sorted prices
    std::vector<int> big(1 << 20);
    for (int i = 0; i < (1 << 20); ++i) big[i] = 2 * i;
    int probes = 0;
    auto it = std::ranges::lower_bound(big, 777'777, [&](int x, int y) { ++probes; return x < y; });
    std::println("found {} probes <= 21: {}", *it, probes <= 21);
}
