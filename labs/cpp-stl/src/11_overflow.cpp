// 11 overflow: int * int is computed in int, whatever the destination
#include <climits>
#include <cstdint>
#include <print>
#include <utility>

int main() {
    int a = 100'000, b = 100'000;
    // long long bad = a * b;   // undefined behaviour: signed overflow
    long long good = static_cast<long long>(a) * b;
    std::println("{} INT_MAX {} LLONG_MAX {}", good, INT_MAX, LLONG_MAX);

    int r = 0;
    bool overflow = __builtin_mul_overflow(a, b, &r);  // GCC/Clang; ckd_mul in C++26
    std::println("checked overflow {} wrapped {}", overflow, r);

    // Unsigned arithmetic is defined: it is arithmetic modulo 2^32
    std::uint32_t seq = 0xFFFF'FFFFu, next = seq + 1u;
    std::println("next sequence {}", next);
    std::println("-1 < 1u is {} but cmp_less is {}", static_cast<unsigned>(-1) < 1u, std::cmp_less(-1, 1u));
}
