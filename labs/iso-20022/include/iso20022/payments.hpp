#pragma once
#include <string>
#include <string_view>
#include <vector>

#include "iso20022/money.hpp"
#include "iso20022/validate.hpp"

namespace iso20022 {

inline constexpr std::string_view kNsPacs008 = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08";
inline constexpr std::string_view kNsPain001 = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09";
inline constexpr std::string_view kNsHead001 = "urn:iso:std:iso:20022:tech:xsd:head.001.001.02";
// Swift and each market infrastructure define their own transport wrapper; this one is ours.
inline constexpr std::string_view kNsEnvelope = "urn:example:teaching:envelope";

struct Party {
    std::string name, iban, agent_bic;
    PostalAddress address;
};

struct CreditTransfer {
    std::string msg_id, created, settlement_date, end_to_end_id, uetr;
    Money amount;
    std::string charge_bearer = "SHAR";
    Party debtor, creditor;
    std::string remittance;
};

struct AppHeader {
    std::string from_bic, to_bic, biz_msg_id, msg_def_id, business_service, created;
};

struct Pacs008Message {
    AppHeader header;
    CreditTransfer tx;
};

Pacs008Message parse_pacs008(std::string_view envelope_xml);
std::string build_pacs008(const AppHeader& h, const CreditTransfer& tx);
std::string build_pain001(const std::string& msg_id, const std::string& created,
                          const std::string& execution_date,
                          const std::vector<CreditTransfer>& txs);
// Verifies NbOfTxs and CtrlSum of a pain.001 against its transactions.
void check_pain001_totals(std::string_view xml);
// Returns the list of business rule violations (empty = accepted).
std::vector<std::string> business_validate(const Pacs008Message& m, AddressPolicy policy);

}  // namespace iso20022
