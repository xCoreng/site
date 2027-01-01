// 22 next_permutation: all orderings in lexicographic order
#include <algorithm>
#include <array>
#include <print>

int main() {
    std::array<char, 3> legs = {'A', 'B', 'C'};  // must start sorted
    int count = 0;
    do {
        std::print("{}{}{} ", legs[0], legs[1], legs[2]);
        ++count;
    } while (std::next_permutation(legs.begin(), legs.end()));
    std::println("| {}", count);

    std::array<int, 4> bits = {0, 0, 1, 1};  // C(4,2) distinct arrangements
    int c = 0;
    do ++c; while (std::ranges::next_permutation(bits).found);
    std::println("C(4,2) = {}", c);
}
