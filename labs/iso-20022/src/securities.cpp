// SECURITIES (sese.025) and REGULATORY REPORTING (auth.030-like). Both SIMPLIFIED.
// How to use: parse_sese025(xml) feeds the position/cash books; build_derivative_report(r)
// produces one trade record.
// Where it applies: CSDs, custodians, brokers, asset managers; trade repository reporting.
#include "iso20022/securities.hpp"

#include <pugixml.hpp>

#include <algorithm>
#include <cctype>
#include <sstream>

#include "iso20022/error.hpp"
#include "iso20022/validate.hpp"
#include "iso20022/xml.hpp"

namespace iso20022 {

// >>> excerpt:sese025
SettlementConfirmation parse_sese025(std::string_view xml) {
    const XmlDoc doc = safe_parse(xml);
    require_root(root_of(doc), "Document", kNsSese025);
    const xmlNode* c = one(root_of(doc), "SctiesSttlmTxConf");
    SettlementConfirmation s;
    s.owner_tx_id = text_at(c, "TxIdDtls/AcctOwnrTxId");
    s.movement = text_at(c, "TxIdDtls/SctiesMvmntTp");  // DELI or RECE
    s.payment = text_at(c, "TxIdDtls/Pmt");             // APMT (against payment) or FREE
    s.settlement_date = text_at(c, "TradDtls/FctvSttlmDt/Dt/Dt");
    s.isin = text_at(c, "FinInstrmId/ISIN");
    s.safekeeping_account = text_at(c, "QtyAndAcctDtls/SfkpgAcct/Id");
    if ((s.movement != "DELI" && s.movement != "RECE") ||
        (s.payment != "APMT" && s.payment != "FREE"))
        throw Error("SESE_CODE", "unknown movement or payment type");
    if (!valid_isin(s.isin)) throw Error("ISIN", s.isin);

    const std::string q = text_at(c, "QtyAndAcctDtls/SttldQty/Qty/Unit");
    s.quantity = parse_scaled5(q);
    if (s.quantity <= 0 || s.quantity % 100000 != 0) throw Error("QTY", "whole units only here");
    s.quantity /= 100000;

    const xmlNode* cash = opt(c, "SttldAmt");
    if ((s.payment == "APMT") != (cash != nullptr))
        throw Error("DVP", "cash leg must exist exactly when against payment");
    if (cash) {
        const xmlNode* a = one(cash, "Amt");
        s.amount = parse_money(text(a), attr(a, "Ccy"));
        const std::string ind = text_at(cash, "CdtDbtInd");
        if (ind != "CRDT" && ind != "DBIT") throw Error("CDTDBT", ind);
        s.cash_credit = ind == "CRDT";
        // Delivering securities receives cash, and the other way round.
        if (s.cash_credit != (s.movement == "DELI")) throw Error("DVP", "legs point the same way");
    }
    return s;
}
// <<< excerpt:sese025

// >>> excerpt:report
// NOT the ESMA / ISO auth.030.001 schema: a minimal record that shows the controls.
std::string build_derivative_report(const DerivativeReport& r) {
    if (!valid_lei(r.reporting_lei) || !valid_lei(r.other_lei)) throw Error("LEI", "check digits");
    if (r.reporting_lei == r.other_lei) throw Error("LEI", "counterparties must differ");
    const bool uti_ok = r.uti.size() > 20 && r.uti.size() <= 52 &&
                        valid_lei(std::string_view(r.uti).substr(0, 20)) &&
                        std::all_of(r.uti.begin(), r.uti.end(), [](unsigned char c) {
                            return std::isdigit(c) || (c >= 'A' && c <= 'Z');
                        });
    if (!uti_ok) throw Error("UTI", "generator LEI + up to 32 upper-case alphanumerics");
    if (r.action != "NEWT" && r.action != "MODI" && r.action != "CORR" && r.action != "TERM")
        throw Error("ACTION", r.action);
    if (r.notional.minor <= 0 || !valid_text(r.executed_at, 35)) throw Error("FIELD", "value/time");

    pugi::xml_document doc;
    auto root = doc.append_child("DerivativeTradeRecord");
    root.append_attribute("xmlns") = "urn:example:teaching:auth030-like";
    auto add = [&root](const char* tag, const std::string& value) {
        auto n = root.append_child(tag);
        n.text().set(value.c_str());
        return n;
    };
    add("ActnTp", r.action);
    add("UnqTxIdr", r.uti);
    add("RptgCtrPtyLEI", r.reporting_lei);
    add("OthrCtrPtyLEI", r.other_lei);
    add("ExctnTmStmp", r.executed_at);
    add("NtnlAmt", format_amount(r.notional)).append_attribute("Ccy") = r.notional.ccy.c_str();
    std::ostringstream os;
    doc.save(os, "  ");
    return os.str();
}
// <<< excerpt:report

}  // namespace iso20022
