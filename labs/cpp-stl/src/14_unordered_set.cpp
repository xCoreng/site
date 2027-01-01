// 14 unordered_set with a user hash: deduplicating executions
#include <cstddef>
#include <cstdint>
#include <print>
#include <unordered_set>

struct ExecId {
    std::uint32_t venue;
    std::uint64_t seq;
    bool operator==(const ExecId&) const = default;
};

// SplitMix64 finaliser: a bijective mix of 64 bits
constexpr std::uint64_t mix(std::uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct ExecHash {
    std::size_t operator()(const ExecId& e) const {
        return mix(mix(e.seq) + e.venue);
    }
};

int main() {
    std::unordered_set<ExecId, ExecHash> seen;
    int accepted = 0, duplicates = 0;
    for (ExecId e : {ExecId{1, 100}, {1, 101}, {2, 100}, {1, 100}})
        seen.insert(e).second ? ++accepted : ++duplicates;
    std::println("accepted {} duplicates {}", accepted, duplicates);

    // Birthday bound: probability of at least one collision among n keys in m slots
    double p_free = 1.0;
    int n = 0;
    constexpr double m = 1 << 20;
    while (p_free > 0.5) p_free *= 1.0 - n++ / m;
    std::println("m=2^20: collision more likely than not from n={}", n);
}
