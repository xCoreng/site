// 19 reserve, emplace_back and move: fewer allocations, fewer copies
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <print>
#include <string>
#include <utility>
#include <vector>

static std::size_t allocations = 0;
void* operator new(std::size_t n) {
    ++allocations;
    if (void* p = std::malloc(n)) return p;
    throw std::bad_alloc{};
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

int main() {
    auto before = allocations;
    {
        std::vector<int> v;
        for (int i = 0; i < 1000; ++i) v.push_back(i);
    }
    auto grown = allocations - before;
    before = allocations;
    {
        std::vector<int> v;
        v.reserve(1000);
        for (int i = 0; i < 1000; ++i) v.push_back(i);
    }
    auto reserved = allocations - before;
    std::println("allocations grown {} reserved {}", grown, reserved);

    std::string symbol(64, 'x');  // longer than the small string buffer
    std::vector<std::string> out;
    out.reserve(2);
    before = allocations;
    out.push_back(symbol);
    auto copy = allocations - before;
    before = allocations;
    out.push_back(std::move(symbol));
    std::println("allocations copy {} move {}", copy, allocations - before);

    std::vector<std::string> names;
    names.reserve(1);
    before = allocations;
    names.emplace_back(64, 'y');  // built in the vector: no temporary, no move
    std::println("allocations emplace {} size {}", allocations - before, names[0].size());
}
