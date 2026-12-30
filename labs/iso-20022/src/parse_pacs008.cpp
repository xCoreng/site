// PARSE pacs.008.001.08 + head.001.001.02 (Business Application Header).
// How to use: auto msg = parse_pacs008(bytes); msg.tx.uetr, msg.tx.amount, msg.tx.debtor.
// Where it applies: inbound side of a correspondent / instant / RTGS payment hub.
#include "iso20022/error.hpp"
#include "iso20022/payments.hpp"
#include "iso20022/xml.hpp"

namespace iso20022 {
namespace {

PostalAddress read_address(const xmlNode* party) {
    PostalAddress a;
    const xmlNode* p = opt(party, "PstlAdr");
    if (!p) return a;
    a.street = opt_text(p, "StrtNm");
    a.building = opt_text(p, "BldgNb");
    a.postcode = opt_text(p, "PstCd");
    a.town = opt_text(p, "TwnNm");
    a.country = opt_text(p, "Ctry");
    for (const xmlNode* l : all(p, "AdrLine")) a.lines.push_back(text(l));
    return a;
}

Party read_party(const xmlNode* tx, const std::string& role) {
    const xmlNode* p = one(tx, role);
    Party out;
    out.name = text_at(p, "Nm");
    out.address = read_address(p);
    out.iban = text_at(tx, role + "Acct/Id/IBAN");  // this lab handles IBAN accounts only
    out.agent_bic = text_at(tx, role + "Agt/FinInstnId/BICFI");
    return out;
}

}  // namespace

// >>> excerpt:parse_pacs008
Pacs008Message parse_pacs008(std::string_view envelope_xml) {
    const XmlDoc doc = safe_parse(envelope_xml);
    const xmlNode* root = root_of(doc);
    require_root(root, "BizMsg", kNsEnvelope);

    // AppHdr and Document live in their own namespaces: find them explicitly.
    const xmlNode* hdr = nullptr;
    const xmlNode* document = nullptr;
    for (const xmlNode* c = root->children; c; c = c->next) {
        if (c->type != XML_ELEMENT_NODE) continue;
        if (name_of(c) == "AppHdr" && ns_of(c) == kNsHead001 && !hdr) hdr = c;
        else if (name_of(c) == "Document" && ns_of(c) == kNsPacs008 && !document) document = c;
        else throw Error("MSG_TYPE", "unexpected or duplicated " + name_of(c));
    }
    if (!hdr || !document) throw Error("XML_MISSING", "AppHdr or Document");

    Pacs008Message m;
    m.header = {text_at(hdr, "Fr/FIId/FinInstnId/BICFI"), text_at(hdr, "To/FIId/FinInstnId/BICFI"),
                text_at(hdr, "BizMsgIdr"),                text_at(hdr, "MsgDefIdr"),
                opt_text(hdr, "BizSvc"),                  text_at(hdr, "CreDt")};
    if (m.header.msg_def_id != "pacs.008.001.08")
        throw Error("MSG_TYPE", "header announces " + m.header.msg_def_id);

    const xmlNode* body = one(document, "FIToFICstmrCdtTrf");
    if (text_at(body, "GrpHdr/NbOfTxs") != "1")
        throw Error("MSG_COUNT", "CBPR+ pacs.008 carries exactly one transaction");
    const xmlNode* tx = one(body, "CdtTrfTxInf");  // throws if repeated
    const xmlNode* amt = one(tx, "IntrBkSttlmAmt");

    CreditTransfer& t = m.tx;
    t.msg_id = text_at(body, "GrpHdr/MsgId");
    t.created = text_at(body, "GrpHdr/CreDtTm");
    t.end_to_end_id = text_at(tx, "PmtId/EndToEndId");
    t.uetr = text_at(tx, "PmtId/UETR");
    t.amount = parse_money(text(amt), attr(amt, "Ccy"));  // exact, or it throws
    t.settlement_date = text_at(tx, "IntrBkSttlmDt");
    t.charge_bearer = text_at(tx, "ChrgBr");
    t.debtor = read_party(tx, "Dbtr");
    t.creditor = read_party(tx, "Cdtr");
    t.remittance = opt_text(tx, "RmtInf/Ustrd");
    return m;
}
// <<< excerpt:parse_pacs008

// >>> excerpt:business_validate
std::vector<std::string> business_validate(const Pacs008Message& m, AddressPolicy policy) {
    std::vector<std::string> errors;
    auto require = [&errors](bool ok, const char* rule) {
        if (!ok) errors.emplace_back(rule);
    };
    const CreditTransfer& t = m.tx;
    require(valid_bic(m.header.from_bic) && valid_bic(m.header.to_bic), "HDR_BIC");
    require(m.header.biz_msg_id == t.msg_id, "HDR_MSGID_MISMATCH");
    require(valid_reference(t.msg_id), "MSGID_CHARS");
    require(valid_reference(t.end_to_end_id), "E2EID_CHARS");
    require(valid_uetr(t.uetr), "UETR_FORMAT");
    require(t.amount.minor > 0, "AMOUNT_NOT_POSITIVE");
    require(t.charge_bearer == "DEBT" || t.charge_bearer == "CRED" ||
                t.charge_bearer == "SHAR" || t.charge_bearer == "SLEV", "CHRGBR_CODE");
    for (const Party* p : {&t.debtor, &t.creditor}) {
        require(valid_text(p->name, 140), "NAME_LENGTH_OR_CHARS");
        require(valid_iban(p->iban), "IBAN");
        require(valid_bic(p->agent_bic), "AGENT_BIC");
        require(address_allowed(p->address, policy), "ADDRESS_RULE");
    }
    require(t.remittance.empty() || valid_text(t.remittance, 140), "REMITTANCE");
    return errors;
}
// <<< excerpt:business_validate

}  // namespace iso20022
