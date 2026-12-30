// MONEY: integer minor units + per-currency exponent. Never binary floating point.
// How to use: parse_money("1250.75","USD") -> {125075,"USD"}; format_amount() writes it back.
// Where it applies: every amount in pain/pacs/camt/sese, ledgers, fees, control sums.
#include "iso20022/money.hpp"

#include <array>
#include <limits>

#include "iso20022/error.hpp"

namespace iso20022 {
namespace {
struct Ccy {
    std::string_view alpha, numeric;
    int exponent;
};
// Teaching subset of ISO 4217. Production code loads the maintained list.
constexpr std::array<Ccy, 12> kCurrencies{{{"USD", "840", 2}, {"EUR", "978", 2},
    {"GBP", "826", 2}, {"BRL", "986", 2}, {"CHF", "756", 2}, {"INR", "356", 2},
    {"JPY", "392", 0}, {"KRW", "410", 0}, {"CLP", "152", 0}, {"KWD", "414", 3},
    {"BHD", "048", 3}, {"CLF", "990", 4}}};
}  // namespace

int minor_exponent(std::string_view ccy) {
    for (const auto& c : kCurrencies)
        if (c.alpha == ccy) return c.exponent;
    throw Error("CCY_UNKNOWN", std::string(ccy));
}

std::string ccy_from_numeric(std::string_view numeric) {
    for (const auto& c : kCurrencies)
        if (c.numeric == numeric) return std::string(c.alpha);
    throw Error("CCY_UNKNOWN", std::string(numeric));
}

std::int64_t checked_add(std::int64_t a, std::int64_t b) {
    std::int64_t r{};
    if (__builtin_add_overflow(a, b, &r)) throw Error("AMT_OVERFLOW", "sum");
    return r;
}

// >>> excerpt:money
// Accepts only  digits [ "." digits ]. No sign, exponent, grouping, comma,
// blanks, ".5" or "5." : anything ambiguous is rejected, never guessed.
static std::int64_t parse_fixed(std::string_view text, int scale) {
    if (text.empty() || text.size() > 19) throw Error("AMT_FORMAT", "length");
    std::int64_t value = 0;
    int integer_digits = 0, fraction_digits = 0;
    bool point = false;
    auto push = [&value](int digit) {
        if (__builtin_mul_overflow(value, 10, &value) ||
            __builtin_add_overflow(value, digit, &value))
            throw Error("AMT_OVERFLOW", "does not fit in 64 bits");
    };
    for (char ch : text) {
        if (ch == '.' && !point && integer_digits > 0) {
            point = true;
        } else if (ch >= '0' && ch <= '9') {
            push(ch - '0');
            ++(point ? fraction_digits : integer_digits);
        } else {
            throw Error("AMT_FORMAT", "unexpected character");
        }
    }
    if (point && fraction_digits == 0) throw Error("AMT_FORMAT", "trailing point");
    if (fraction_digits > scale) throw Error("AMT_DECIMALS", "too many decimals");
    for (int i = fraction_digits; i < scale; ++i) push(0);
    return value;
}

Money parse_money(std::string_view text, std::string_view ccy) {
    // The exponent comes from the currency: JPY 0, USD 2, KWD 3.
    return Money{parse_fixed(text, minor_exponent(ccy)), std::string(ccy)};
}
// <<< excerpt:money

static std::string format_fixed(std::int64_t v, int scale) {
    if (v < 0) throw Error("AMT_NEGATIVE", "ISO 20022 amounts carry sign in CdtDbtInd");
    std::string s = std::to_string(v);
    if (scale == 0) return s;
    if (s.size() <= static_cast<std::size_t>(scale)) s.insert(0, scale + 1 - s.size(), '0');
    s.insert(s.size() - scale, 1, '.');
    return s;
}

std::string format_amount(const Money& m) { return format_fixed(m.minor, minor_exponent(m.ccy)); }
std::int64_t parse_scaled5(std::string_view t) { return parse_fixed(t, 5); }
std::string format_scaled5(std::int64_t v) {
    std::string s = format_fixed(v, 5);
    s.erase(s.find_last_not_of('0') + 1);  // the point stops the trim for whole numbers
    if (s.back() == '.') s.pop_back();
    return s;
}

}  // namespace iso20022
