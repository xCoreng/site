// 13 array: fixed size, no heap, address = base + i * sizeof(T)
#include <array>
#include <cstddef>
#include <cstdint>
#include <print>

struct Level { std::int64_t price; std::int64_t qty; };
constexpr std::size_t depth = 5;

constexpr std::int64_t total(const std::array<Level, depth>& side) {
    std::int64_t s = 0;
    for (const auto& l : side) s += l.qty;
    return s;
}

int main() {
    constexpr std::array<Level, depth> bids{{{9999, 10}, {9998, 20}, {9997, 30}, {9996, 40}, {9995, 50}}};
    static_assert(total(bids) == 150);  // evaluated by the compiler
    static_assert(sizeof(bids) == depth * sizeof(Level));
    auto stride = reinterpret_cast<const char*>(&bids[3]) - reinterpret_cast<const char*>(&bids[0]);
    std::println("bytes {} offset of [3] {} total {}", sizeof(bids), stride, total(bids));
}
