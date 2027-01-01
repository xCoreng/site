// 21 erase_if and unique: stable compaction in one pass
#include <algorithm>
#include <print>
#include <vector>

struct Quote { int bid; int ask; };

int main() {
    std::vector<int> qty = {100, 0, 50, 0, 0, 70};
    auto removed = std::erase_if(qty, [](int q) { return q == 0; });
    std::print("removed {} :", removed);
    for (int q : qty) std::print(" {}", q);
    std::println("");

    // unique removes only CONSECUTIVE duplicates: conflate unchanged quotes
    std::vector<Quote> quotes = {{99, 101}, {99, 101}, {100, 101}, {99, 101}, {99, 101}};
    auto tail = std::ranges::unique(quotes, [](Quote a, Quote b) { return a.bid == b.bid && a.ask == b.ask; });
    quotes.erase(tail.begin(), tail.end());
    for (auto q : quotes) std::print("{}/{} ", q.bid, q.ask);
    std::println("");
}
