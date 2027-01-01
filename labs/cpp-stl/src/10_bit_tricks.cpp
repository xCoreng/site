// 10 bit tricks: two's complement identities
#include <bit>
#include <bitset>
#include <cstdint>
#include <print>

int main() {
    unsigned n = 12;  // binary 1100
    std::println("popcount {} drop {} {}", std::popcount(n), n & (n - 1), (n & 1) ? "odd" : "even");
    std::println("{} {}", std::bitset<8>(n).to_string(), 1 << 10);
    std::println("lowest set bit {}", n & (0u - n));

    // Occupied price levels as a 64-bit mask: best bid = highest set bit
    std::uint64_t bids = 0;
    for (int level : {3, 17, 42}) bids |= std::uint64_t{1} << level;
    std::println("best bid level {}", 63 - std::countl_zero(bids));
    for (auto m = bids; m != 0; m &= m - 1) std::print("{} ", std::countr_zero(m));
    std::println("");
}
