// 28 flat_map (C++23): a sorted vector with a map interface
#include <flat_map>
#include <functional>
#include <print>

int main() {
    std::flat_map<int, int, std::greater<>> bids;  // price -> quantity
    for (int p : {9997, 9999, 9998}) bids[p] += 100;
    bids[9999] += 20;
    for (auto [p, q] : bids) std::print("{}x{} ", p, q);
    std::println("");

    // Keys are contiguous: distance from the best price is an iterator difference
    auto it = bids.find(9997);
    std::println("levels from best {}", it - bids.begin());
    const auto* k = &bids.keys()[0];
    std::println("contiguous keys {}", &bids.keys()[2] == k + 2);
}
