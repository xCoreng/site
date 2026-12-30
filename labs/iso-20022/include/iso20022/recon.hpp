#pragma once
#include <string>
#include <string_view>
#include <vector>

#include "iso20022/money.hpp"

namespace iso20022 {

inline constexpr std::string_view kNsCamt053 = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08";

struct Entry {
    Money amount;
    bool credit{};  // from the account owner's point of view
    std::string uetr, end_to_end_id, bank_ref;
};

struct Statement {
    std::string id, iban, ccy;
    std::int64_t opening = 0, closing = 0;  // signed minor units
    std::vector<Entry> entries;             // booked only
};

struct LedgerItem {
    std::string ledger_id;
    Money amount;
    bool credit{};
    std::string uetr, end_to_end_id;
};

struct Reconciliation {
    std::vector<std::pair<std::string, std::string>> matched;  // ledger_id, bank_ref
    std::vector<std::string> amount_breaks;                    // ledger_id
    std::vector<std::string> only_in_bank;                     // bank_ref
    std::vector<std::string> only_in_ledger;                   // ledger_id
};

Statement parse_camt053(std::string_view xml);
Reconciliation reconcile(const Statement& s, const std::vector<LedgerItem>& ledger);

}  // namespace iso20022
