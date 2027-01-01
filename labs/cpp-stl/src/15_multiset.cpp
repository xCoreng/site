// 15 multiset and multimap: equal keys are kept
#include <iterator>
#include <map>
#include <print>
#include <set>
#include <string>

int main() {
    std::multiset<int> window = {5, 3, 5, 9, 5};
    std::println("count(5) {} size {}", window.count(5), window.size());
    window.erase(window.find(5));           // one copy
    std::println("after erase one: {}", window.count(5));

    // Orders at the same price keep insertion order (guaranteed since C++11)
    std::multimap<int, std::string> book;
    book.emplace(100, "first");
    book.emplace(100, "second");
    book.emplace(99, "other");
    auto [lo, hi] = book.equal_range(100);
    for (auto it = lo; it != hi; ++it) std::print("{} ", it->second);
    std::println("| {}", std::distance(lo, hi));

    // Median of a sliding window: walk to the middle, O(n)
    std::println("median {}", *std::next(window.begin(), window.size() / 2));
}
