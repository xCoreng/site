#pragma once
#include <cstdint>
#include <string>
#include <string_view>

namespace iso20022 {

struct Money {
    std::int64_t minor{};  // integer minor units (cents, yen, fils)
    std::string ccy;       // ISO 4217 alphabetic code
    bool operator==(const Money&) const = default;
};

int minor_exponent(std::string_view ccy);
std::string ccy_from_numeric(std::string_view numeric);
Money parse_money(std::string_view text, std::string_view ccy);
std::string format_amount(const Money& m);
std::int64_t checked_add(std::int64_t a, std::int64_t b);

// Currency-agnostic decimal (ISO 20022 DecimalNumber, e.g. CtrlSum) at scale 5.
std::int64_t parse_scaled5(std::string_view text);
std::string format_scaled5(std::int64_t v);

}  // namespace iso20022
