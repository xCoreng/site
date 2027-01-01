// 05 pair and sort: lexicographic order, Theta(n log n) comparisons
#include <algorithm>
#include <print>
#include <utility>
#include <vector>

int main() {
    std::vector<std::pair<int, char>> v = {{2, 'b'}, {1, 'z'}, {2, 'a'}};
    std::ranges::sort(v);  // first, then second
    for (auto [n, c] : v) std::print("{}{} ", n, c);
    std::println("");
    std::ranges::sort(v, {}, &std::pair<int, char>::second);  // by the char
    for (auto [n, c] : v) std::print("{}", c);
    std::println("");

    // Price priority, then time priority: stable_sort keeps arrival order
    struct Order { int price; char id; };
    std::vector<Order> bids = {{99, 'A'}, {100, 'B'}, {99, 'C'}, {100, 'D'}};
    std::ranges::stable_sort(bids, std::greater<>{}, &Order::price);
    for (auto o : bids) std::print("{}@{} ", o.id, o.price);
    std::println("");

    int comparisons = 0;
    std::vector<int> x = {7, 2, 9, 4, 1, 8, 3, 6};
    std::ranges::sort(x, [&](int a, int b) { ++comparisons; return a < b; });
    std::println("n=8 sorted {} within 40 comparisons: {}",
                 std::ranges::is_sorted(x), comparisons <= 40);
}
