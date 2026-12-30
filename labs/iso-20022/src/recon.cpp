// camt.053 RECONCILIATION against an internal ledger.
// How to use: auto s = parse_camt053(xml); auto r = reconcile(s, ledgerItems);
// Where it applies: corporate treasury, nostro reconciliation, fund administrators,
// payment institutions safeguarding client money, custodians.
#include "iso20022/recon.hpp"

#include <set>

#include "iso20022/error.hpp"
#include "iso20022/xml.hpp"

namespace iso20022 {
namespace {
bool is_credit(const xmlNode* n) {
    const std::string v = text_at(n, "CdtDbtInd");
    if (v != "CRDT" && v != "DBIT") throw Error("CDTDBT", v);
    return v == "CRDT";
}
Money money_at(const xmlNode* n, const std::string& account_ccy) {
    const xmlNode* a = one(n, "Amt");
    const Money m = parse_money(text(a), attr(a, "Ccy"));
    if (m.ccy != account_ccy) throw Error("CCY_MISMATCH", m.ccy + " on " + account_ccy);
    return m;
}
}  // namespace

// >>> excerpt:camt053
Statement parse_camt053(std::string_view xml) {
    const XmlDoc doc = safe_parse(xml);
    require_root(root_of(doc), "Document", kNsCamt053);
    const xmlNode* st = one(root_of(doc), "BkToCstmrStmt/Stmt");
    Statement s;
    s.id = text_at(st, "Id");
    s.iban = text_at(st, "Acct/Id/IBAN");
    s.ccy = text_at(st, "Acct/Ccy");

    bool opening = false, closing = false;
    for (const xmlNode* b : all(st, "Bal")) {
        const std::string code = text_at(b, "Tp/CdOrPrtry/Cd");
        const std::int64_t v = money_at(b, s.ccy).minor * (is_credit(b) ? 1 : -1);
        if ((code == "OPBD" && opening) || (code == "CLBD" && closing))
            throw Error("BAL_DUPLICATE", code);  // never pick one of two balances
        if (code == "OPBD") { s.opening = v; opening = true; }
        if (code == "CLBD") { s.closing = v; closing = true; }
    }
    if (!opening || !closing) throw Error("BAL_MISSING", "need OPBD and CLBD");

    std::int64_t running = s.opening;
    for (const xmlNode* n : all(st, "Ntry")) {
        const std::string sts = text_at(n, "Sts/Cd");
        if (sts == "PDNG" || sts == "INFO" || sts == "FUTR") continue;  // not money yet
        if (sts != "BOOK") throw Error("NTRY_STATUS", sts);  // unknown = stop
        if (all(one(n, "NtryDtls"), "TxDtls").size() != 1)
            throw Error("BATCH_UNSUPPORTED", "one TxDtls per entry in this lab");
        const xmlNode* refs = one(n, "NtryDtls/TxDtls/Refs");
        Entry e{money_at(n, s.ccy), is_credit(n), opt_text(refs, "UETR"),
                opt_text(refs, "EndToEndId"), text_at(n, "AcctSvcrRef")};
        running = checked_add(running, e.credit ? e.amount.minor : -e.amount.minor);
        s.entries.push_back(std::move(e));
    }
    // Completeness proof: a lost page or a dropped entry breaks this equation.
    if (running != s.closing) throw Error("BALANCE_BREAK", "OPBD + entries != CLBD");
    return s;
}
// <<< excerpt:camt053

// >>> excerpt:reconcile
Reconciliation reconcile(const Statement& s, const std::vector<LedgerItem>& ledger) {
    std::set<std::string> refs;
    for (const auto& e : s.entries)
        if (!refs.insert(e.bank_ref).second) throw Error("DUPLICATE_ENTRY", e.bank_ref);

    Reconciliation r;
    std::vector<bool> used(s.entries.size(), false), done(ledger.size(), false);
    // Strongest evidence first, over the WHOLE ledger: 1) UETR and exact amount,
    // 2) UETR with another amount (a break), 3) EndToEndId when one side has no UETR.
    for (int pass = 1; pass <= 3; ++pass) {
        for (std::size_t k = 0; k < ledger.size(); ++k) {
            const LedgerItem& item = ledger[k];
            for (std::size_t i = 0; i < s.entries.size() && !done[k]; ++i) {
                const Entry& e = s.entries[i];
                if (used[i] || e.credit != item.credit) continue;
                const bool by_uetr = !item.uetr.empty() && e.uetr == item.uetr;
                const bool by_e2e = (item.uetr.empty() || e.uetr.empty()) &&
                                    e.end_to_end_id == item.end_to_end_id &&
                                    !item.end_to_end_id.empty() &&
                                    item.end_to_end_id != "NOTPROVIDED" && e.amount == item.amount;
                const bool same_key = pass == 1   ? by_uetr && e.amount == item.amount
                                      : pass == 2 ? by_uetr
                                                  : by_e2e;
                if (!same_key) continue;
                used[i] = done[k] = true;
                if (e.amount == item.amount) r.matched.emplace_back(item.ledger_id, e.bank_ref);
                else r.amount_breaks.push_back(item.ledger_id);  // no silent tolerance
            }
        }
    }
    for (std::size_t k = 0; k < ledger.size(); ++k)
        if (!done[k]) r.only_in_ledger.push_back(ledger[k].ledger_id);
    for (std::size_t i = 0; i < s.entries.size(); ++i)
        if (!used[i]) r.only_in_bank.push_back(s.entries[i].bank_ref);
    return r;
}
// <<< excerpt:reconcile

}  // namespace iso20022
