// 07 <algorithm> and <numeric>: a fold over a range
#include <algorithm>
#include <cstdint>
#include <functional>
#include <numeric>
#include <print>
#include <vector>

int main() {
    std::vector<int> a = {3, 1, 4, 1, 5};
    std::println("max {} sum {} ones {}", std::ranges::max(a),
                 std::accumulate(a.begin(), a.end(), 0), std::ranges::count(a, 1));
    std::ranges::reverse(a);
    std::println("a[0] {}", a[0]);

    // VWAP in integer ticks: the numerator must be 64 bit
    std::vector<std::int64_t> price = {10000, 10001, 10003}, qty = {300, 500, 200};
    auto notional = std::inner_product(price.begin(), price.end(), qty.begin(), std::int64_t{0});
    auto volume = std::reduce(qty.begin(), qty.end());
    std::println("vwap {:.2f} ticks", double(notional) / double(volume));

    // Floating point addition is not associative
    std::println("(0.1+0.2)+0.3 == 0.1+(0.2+0.3): {}", (0.1 + 0.2) + 0.3 == 0.1 + (0.2 + 0.3));
}
