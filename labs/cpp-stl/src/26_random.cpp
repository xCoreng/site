// 26 <random>: seeded engine, explicit distribution
#include <cmath>
#include <cstdint>
#include <print>
#include <random>

int main() {
    std::mt19937 gen(5489);                  // the default seed
    gen.discard(9999);
    std::println("10000th output {}", gen());  // fixed by the standard

    // Modulo bias: map a 3-bit generator (0..7) onto 0..2
    int hits[3] = {};
    for (int x = 0; x < 8; ++x) ++hits[x % 3];
    std::println("x % 3 counts {} {} {}", hits[0], hits[1], hits[2]);

    // Monte Carlo: P(standard normal > 1), error shrinks as 1/sqrt(n)
    std::mt19937_64 g(2027);
    std::normal_distribution<double> z;
    const int n = 1'000'000;
    int above = 0;
    for (int i = 0; i < n; ++i) above += z(g) > 1.0;
    double p = double(above) / n, exact = 0.5 * std::erfc(1.0 / std::sqrt(2.0));
    double se = std::sqrt(exact * (1 - exact) / n);
    std::println("exact {:.4f} within 4 standard errors {}", exact, std::fabs(p - exact) < 4 * se);
}
