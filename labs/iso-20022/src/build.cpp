// BUILD pain.001.001.09 and pacs.008.001.08.
// How to use: fill CreditTransfer, call build_pain001 / build_pacs008.
// Where it applies: pain.001 = customer (corporate ERP) to bank; pacs.008 = bank to bank.
#include <pugixml.hpp>

#include <set>
#include <sstream>

#include "iso20022/error.hpp"
#include "iso20022/payments.hpp"
#include "iso20022/xml.hpp"

namespace iso20022 {
namespace {

// >>> excerpt:escaping
// Never concatenate strings into XML. The serialiser escapes & < > and quotes; we
// refuse what escaping cannot fix (control characters, broken UTF-8, over-length).
pugi::xml_node add(pugi::xml_node parent, const char* tag, std::string_view value,
                   std::size_t max_chars = 35) {
    if (!valid_text(value, max_chars)) throw Error("FIELD_INVALID", tag);
    pugi::xml_node n = parent.append_child(tag);
    n.append_child(pugi::node_pcdata).set_value(std::string(value).c_str());
    return n;
}

void add_amount(pugi::xml_node parent, const char* tag, const Money& m) {
    if (m.minor <= 0) throw Error("AMT_NOT_POSITIVE", tag);
    pugi::xml_node n = add(parent, tag, format_amount(m));
    n.append_attribute("Ccy") = m.ccy.c_str();
}

std::string serialise(const pugi::xml_document& doc) {
    std::ostringstream os;
    doc.save(os, "  ", pugi::format_indent, pugi::encoding_utf8);
    return os.str();
}
// <<< excerpt:escaping

void add_address(pugi::xml_node party, const PostalAddress& a) {
    if (a.empty()) return;
    if (classify(a) == AddressKind::Invalid) throw Error("ADDRESS_RULE", "invalid address");
    pugi::xml_node p = party.append_child("PstlAdr");
    if (!a.street.empty()) add(p, "StrtNm", a.street, 70);  // element order follows the schema
    if (!a.building.empty()) add(p, "BldgNb", a.building, 16);
    if (!a.postcode.empty()) add(p, "PstCd", a.postcode, 16);
    if (!a.town.empty()) add(p, "TwnNm", a.town, 35);
    if (!a.country.empty()) add(p, "Ctry", a.country, 2);
    for (const auto& line : a.lines) add(p, "AdrLine", line, 70);
}

void add_fi(pugi::xml_node parent, const char* tag, const std::string& bic) {
    if (!valid_bic(bic)) throw Error("BIC", tag);
    add(parent.append_child(tag).append_child("FinInstnId"), "BICFI", bic);
}

void add_party(pugi::xml_node tx, const char* tag, const Party& p) {
    pugi::xml_node n = tx.append_child(tag);
    add(n, "Nm", p.name, 140);
    add_address(n, p.address);
}

void add_account(pugi::xml_node tx, const char* tag, const std::string& iban) {
    if (!valid_iban(iban)) throw Error("IBAN", tag);
    add(tx.append_child(tag).append_child("Id"), "IBAN", iban, 34);
}

void check_ids(const CreditTransfer& t) {
    if (!valid_reference(t.end_to_end_id)) throw Error("E2EID_CHARS", t.end_to_end_id);
    if (!valid_uetr(t.uetr)) throw Error("UETR_FORMAT", t.uetr);
}

}  // namespace

// >>> excerpt:build_pacs008
std::string build_pacs008(const AppHeader& h, const CreditTransfer& t) {
    check_ids(t);
    if (!valid_reference(t.msg_id) || h.biz_msg_id != t.msg_id) throw Error("MSGID", t.msg_id);
    pugi::xml_document doc;
    auto env = doc.append_child("BizMsg");
    env.append_attribute("xmlns") = std::string(kNsEnvelope).c_str();

    auto hdr = env.append_child("AppHdr");
    hdr.append_attribute("xmlns") = std::string(kNsHead001).c_str();
    add_fi(hdr.append_child("Fr"), "FIId", h.from_bic);
    add_fi(hdr.append_child("To"), "FIId", h.to_bic);
    add(hdr, "BizMsgIdr", h.biz_msg_id);
    add(hdr, "MsgDefIdr", "pacs.008.001.08");
    add(hdr, "BizSvc", h.business_service);
    add(hdr, "CreDt", h.created);

    auto document = env.append_child("Document");
    document.append_attribute("xmlns") = std::string(kNsPacs008).c_str();
    auto body = document.append_child("FIToFICstmrCdtTrf");
    auto grp = body.append_child("GrpHdr");
    add(grp, "MsgId", t.msg_id);
    add(grp, "CreDtTm", t.created);
    add(grp, "NbOfTxs", "1");
    add(grp.append_child("SttlmInf"), "SttlmMtd", "INDA");

    auto tx = body.append_child("CdtTrfTxInf");  // child order is fixed by the schema
    auto ids = tx.append_child("PmtId");
    add(ids, "EndToEndId", t.end_to_end_id);
    add(ids, "UETR", t.uetr, 36);
    add_amount(tx, "IntrBkSttlmAmt", t.amount);
    add(tx, "IntrBkSttlmDt", t.settlement_date);
    add(tx, "ChrgBr", t.charge_bearer);
    add_party(tx, "Dbtr", t.debtor);
    add_account(tx, "DbtrAcct", t.debtor.iban);
    add_fi(tx, "DbtrAgt", t.debtor.agent_bic);
    add_fi(tx, "CdtrAgt", t.creditor.agent_bic);
    add_party(tx, "Cdtr", t.creditor);
    add_account(tx, "CdtrAcct", t.creditor.iban);
    if (!t.remittance.empty()) add(tx.append_child("RmtInf"), "Ustrd", t.remittance, 140);
    return serialise(doc);
}
// <<< excerpt:build_pacs008

// >>> excerpt:build_pain001
std::string build_pain001(const std::string& msg_id, const std::string& created,
                          const std::string& execution_date,
                          const std::vector<CreditTransfer>& txs) {
    if (txs.empty() || !valid_reference(msg_id)) throw Error("MSGID", "bad id or empty batch");
    std::int64_t ctrl = 0;
    std::set<std::string> uetrs;
    for (const auto& t : txs) {
        check_ids(t);
        if (!uetrs.insert(t.uetr).second) throw Error("UETR_DUPLICATE", t.uetr);
        if (t.debtor.iban != txs.front().debtor.iban) throw Error("DEBTOR", "one debtor per PmtInf");
        ctrl = checked_add(ctrl, parse_scaled5(format_amount(t.amount)));
    }
    pugi::xml_document doc;
    auto document = doc.append_child("Document");
    document.append_attribute("xmlns") = std::string(kNsPain001).c_str();
    auto body = document.append_child("CstmrCdtTrfInitn");
    auto grp = body.append_child("GrpHdr");
    add(grp, "MsgId", msg_id);
    add(grp, "CreDtTm", created);
    add(grp, "NbOfTxs", std::to_string(txs.size()));
    add(grp, "CtrlSum", format_scaled5(ctrl));
    add(grp.append_child("InitgPty"), "Nm", txs.front().debtor.name, 140);

    auto info = body.append_child("PmtInf");
    add(info, "PmtInfId", msg_id);
    add(info, "PmtMtd", "TRF");
    add(info.append_child("ReqdExctnDt"), "Dt", execution_date);
    add_party(info, "Dbtr", txs.front().debtor);
    add_account(info, "DbtrAcct", txs.front().debtor.iban);
    add_fi(info, "DbtrAgt", txs.front().debtor.agent_bic);
    for (const auto& t : txs) {
        auto tx = info.append_child("CdtTrfTxInf");
        auto ids = tx.append_child("PmtId");
        add(ids, "EndToEndId", t.end_to_end_id);
        add(ids, "UETR", t.uetr, 36);
        add_amount(tx.append_child("Amt"), "InstdAmt", t.amount);
        add_fi(tx, "CdtrAgt", t.creditor.agent_bic);
        add_party(tx, "Cdtr", t.creditor);
        add_account(tx, "CdtrAcct", t.creditor.iban);
        if (!t.remittance.empty()) add(tx.append_child("RmtInf"), "Ustrd", t.remittance, 140);
    }
    return serialise(doc);
}
// <<< excerpt:build_pain001

// >>> excerpt:control_sum
void check_pain001_totals(std::string_view xml) {
    const XmlDoc doc = safe_parse(xml);
    require_root(root_of(doc), "Document", kNsPain001);
    const xmlNode* body = one(root_of(doc), "CstmrCdtTrfInitn");
    std::int64_t sum = 0;
    std::size_t count = 0;
    std::set<std::string> uetrs;
    for (const xmlNode* info : all(body, "PmtInf")) {
        for (const xmlNode* tx : all(info, "CdtTrfTxInf")) {
            const xmlNode* amt = one(tx, "Amt/InstdAmt");
            const Money m = parse_money(text(amt), attr(amt, "Ccy"));  // validates decimals
            sum = checked_add(sum, parse_scaled5(format_amount(m)));   // CtrlSum mixes currencies
            const std::string uetr = opt_text(tx, "PmtId/UETR");
            if (!uetr.empty() && !uetrs.insert(uetr).second) throw Error("UETR_DUPLICATE", uetr);
            ++count;
        }
    }
    if (count == 0) throw Error("NO_TRANSACTION", "an empty batch is not a payment file");
    if (text_at(body, "GrpHdr/NbOfTxs") != std::to_string(count))
        throw Error("NBOFTXS_MISMATCH", "declared count differs from content");
    if (parse_scaled5(text_at(body, "GrpHdr/CtrlSum")) != sum)
        throw Error("CTRLSUM_MISMATCH", "computed " + format_scaled5(sum));
}
// <<< excerpt:control_sum

}  // namespace iso20022
