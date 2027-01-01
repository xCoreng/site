// 18 span (C++20): a view over contiguous elements
#include <array>
#include <cstddef>
#include <cstdint>
#include <print>
#include <span>
#include <vector>

std::int64_t volume(std::span<const std::int64_t> q) {
    std::int64_t s = 0;
    for (auto x : q) s += x;
    return s;
}

std::uint32_t big_endian_u32(std::span<const std::byte, 4> b) {
    std::uint32_t v = 0;
    for (auto x : b) v = v << 8 | std::to_integer<std::uint32_t>(x);
    return v;
}

int main() {
    std::vector<std::int64_t> v = {10, 20, 30, 40};
    std::array<std::int64_t, 2> a = {1, 2};
    std::println("{} {} {}", volume(v), volume(a), volume(std::span(v).subspan(1, 2)));

    std::array<std::byte, 8> packet{};
    packet[3] = std::byte{42};
    packet[6] = std::byte{1};
    std::span<const std::byte> p(packet);
    std::println("seq {} qty {}", big_endian_u32(p.first<4>()), big_endian_u32(p.subspan<4, 4>()));
}
