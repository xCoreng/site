// 01 vector: contiguous storage, amortised O(1) push_back
#include <algorithm>
#include <cstddef>
#include <print>
#include <vector>

int main() {
    std::vector<int> v = {5, 1, 4};
    v.push_back(2);
    std::ranges::sort(v);
    for (int x : v) std::print("{} ", x);
    std::println("| size {} back {}", v.size(), v.back());

    std::vector<std::vector<int>> grid(3, std::vector<int>(2, 0));
    std::println("grid {}x{}", grid.size(), grid[0].size());

    // Count reallocations and element moves for n appends
    std::vector<int> ticks;
    std::size_t reallocations = 0, moved = 0;
    constexpr int n = 1'000'000;
    for (int i = 0; i < n; ++i) {
        if (ticks.size() == ticks.capacity()) {
            ++reallocations;
            moved += ticks.size();
        }
        ticks.push_back(i);
    }
    std::println("n {} reallocations {} moved {} moves/push {:.3f}",
                 n, reallocations, moved, double(moved) / n);
}
