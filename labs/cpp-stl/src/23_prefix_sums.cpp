// 23 prefix sums: O(n) build, O(1) range query
#include <cstdint>
#include <functional>
#include <numeric>
#include <print>
#include <vector>

int main() {
    std::vector<std::int64_t> volume = {5, 3, 8, 1, 9, 2};  // per price level
    std::vector<std::int64_t> pre(volume.size() + 1, 0);
    std::inclusive_scan(volume.begin(), volume.end(), pre.begin() + 1);
    auto range = [&](int l, int r) { return pre[r] - pre[l]; };  // [l, r)
    std::println("[1,4) {} total {}", range(1, 4), range(0, 6));

    std::vector<std::int64_t> back(volume.size());
    std::adjacent_difference(pre.begin() + 1, pre.end(), back.begin());
    std::println("inverse recovers input {}", back == volume);

    // Any associative operation works for scans: running maximum
    std::vector<std::int64_t> high(volume.size());
    std::inclusive_scan(volume.begin(), volume.end(), high.begin(),
                        [](auto a, auto b) { return a > b ? a : b; });
    for (auto h : high) std::print("{} ", h);
    std::println("");
}
