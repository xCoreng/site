// 25 <bit> (C++20): powers of two and a ring buffer
#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <print>

template <class T, std::size_t N>
    requires(std::has_single_bit(N))
class Ring {  // single-threaded; a producer/consumer queue also needs atomics
    std::array<T, N> data_{};
    std::uint64_t head_ = 0, tail_ = 0;
public:
    bool push(const T& x) {
        if (head_ - tail_ == N) return false;
        data_[head_++ & (N - 1)] = x;  // same as head % N
        return true;
    }
    bool pop(T& x) {
        if (head_ == tail_) return false;
        x = data_[tail_++ & (N - 1)];
        return true;
    }
};

int main() {
    std::println("ceil {} floor {} width {}", std::bit_ceil(1000u), std::bit_floor(1000u), std::bit_width(1000u));
    Ring<int, 4> r;
    int accepted = 0;
    for (int i = 1; i <= 6; ++i) accepted += r.push(i);
    int first = 0;
    r.pop(first);
    std::println("accepted {} first {} push again {}", accepted, first, r.push(7));
}
