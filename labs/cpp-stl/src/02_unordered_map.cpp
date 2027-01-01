// 02 unordered_map: hashing, average O(1), worst case O(n)
#include <print>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> freq;
    for (const char* w : {"a", "b", "a"}) ++freq[w];
    std::println("a {} z {} size {}", freq["a"], freq.count("z"), freq.size());

    // operator[] on a missing key INSERTS a value-initialised element
    [[maybe_unused]] int ghost = freq["z"];
    std::println("after freq[\"z\"]: size {}", freq.size());

    std::unordered_map<long, int> orders;  // order id -> quantity
    orders.reserve(100'000);
    const auto buckets = orders.bucket_count();
    for (long id = 0; id < 100'000; ++id) orders.emplace(id * 7 + 1, 100);
    std::println("load factor <= max: {} rehashed: {}",
                 orders.load_factor() <= orders.max_load_factor(),
                 orders.bucket_count() != buckets);
}
