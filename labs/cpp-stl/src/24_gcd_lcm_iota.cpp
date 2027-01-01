// 24 gcd, lcm, iota: number theory from <numeric>
#include <algorithm>
#include <numeric>
#include <print>
#include <vector>

int euclid_steps(int a, int b) {
    int steps = 0;
    while (b != 0) { int r = a % b; a = b; b = r; ++steps; }
    return steps;
}

int main() {
    // Lot sizes of two legs: smallest quantity that is a whole number of both lots
    std::println("gcd {} lcm {}", std::gcd(100, 75), std::lcm(100, 75));
    std::println("steps random-like {} fibonacci {}", euclid_steps(1000, 24), euclid_steps(89, 55));

    // iota builds an index vector: rank instruments without moving them
    std::vector<int> spread = {7, 2, 9, 4};
    std::vector<int> idx(spread.size());
    std::iota(idx.begin(), idx.end(), 0);
    std::ranges::sort(idx, {}, [&](int i) { return spread[i]; });
    for (int i : idx) std::print("{} ", i);
    std::println("");
}
