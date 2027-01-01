// 12 value or reference in range-for, and lambdas
#include <print>
#include <string>
#include <vector>

struct Position {
    static inline int copies = 0;
    int qty = 0;
    Position(int q) : qty(q) {}
    Position(const Position& o) : qty(o.qty) { ++copies; }
};

int main() {
    std::vector<int> v = {1, 2, 3};
    for (int x : v) x *= 2;
    std::print("{} ", v[0]);
    for (int& x : v) x *= 2;
    std::println("{}", v[0]);

    std::vector<Position> book;
    book.reserve(3);
    for (int q : {10, 20, 30}) book.emplace_back(q);
    for (auto p : book) p.qty += 1;         // three copies, nothing changes
    std::println("copies {} qty {}", Position::copies, book[0].qty);
    for (auto& p : book) p.qty += 1;        // no copies, book changes
    std::println("copies {} qty {}", Position::copies, book[0].qty);

    auto sq = [](int x) { return x * x; };
    std::println("{}", sq(7));
}
