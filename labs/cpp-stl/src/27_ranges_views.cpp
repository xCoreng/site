// 27 ranges and views: lazy composition
#include <print>
#include <ranges>
#include <vector>

int main() {
    std::vector<int> price = {100, 103, 101, 106, 110, 108, 115};
    int calls = 0;
    auto signal = price
        | std::views::adjacent_transform<2>([&](int a, int b) { ++calls; return b - a; })
        | std::views::filter([](int d) { return d > 0; })
        | std::views::take(2);
    std::println("calls before iteration {}", calls);
    for (int d : signal) std::print("{} ", d);
    std::println("| calls after {}", calls);

    for (auto [i, p] : std::views::enumerate(price) | std::views::stride(3))
        std::print("{}:{} ", i, p);
    std::println("");
}
