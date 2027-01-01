// 03 set and map: balanced search trees, O(log n), ordered iteration
#include <functional>
#include <map>
#include <print>
#include <set>
#include <string>

int main() {
    std::set<int> s = {5, 1, 5, 3};
    for (int x : s) std::print("{} ", x);
    std::println("| lower_bound(4) {}", *s.lower_bound(4));

    std::map<std::string, int> m = {{"b", 2}, {"a", 1}};
    std::println("first key {}", m.begin()->first);

    // A two-sided book: price in ticks -> resting quantity
    std::map<int, int, std::greater<>> bids = {{9998, 300}, {9999, 120}};
    std::map<int, int> asks = {{10002, 200}, {10001, 80}};
    std::println("best bid {} best ask {} spread {}", bids.begin()->first,
                 asks.begin()->first, asks.begin()->first - bids.begin()->first);
}
