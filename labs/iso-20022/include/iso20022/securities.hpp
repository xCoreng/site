#pragma once
#include <string>
#include <string_view>

#include "iso20022/money.hpp"

namespace iso20022 {

// Version differs between CSDs and market practices: confirm the one yours mandates.
inline constexpr std::string_view kNsSese025 = "urn:iso:std:iso:20022:tech:xsd:sese.025.001.09";

struct SettlementConfirmation {
    std::string owner_tx_id, movement, payment, settlement_date, isin, safekeeping_account;
    std::int64_t quantity = 0;  // whole units in this lab
    Money amount;               // zero for free-of-payment
    bool cash_credit = false;
};

struct DerivativeReport {
    std::string uti, reporting_lei, other_lei, action, executed_at;
    Money notional;
};

SettlementConfirmation parse_sese025(std::string_view xml);
std::string build_derivative_report(const DerivativeReport& r);

}  // namespace iso20022
