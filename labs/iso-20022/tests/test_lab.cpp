#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_exception.hpp>
#include <catch2/matchers/catch_matchers_predicate.hpp>

#include <fstream>
#include <random>
#include <sstream>

#include "iso20022/card.hpp"
#include "iso20022/error.hpp"
#include "iso20022/payments.hpp"
#include "iso20022/recon.hpp"
#include "iso20022/securities.hpp"
#include "iso20022/status.hpp"
#include "iso20022/xml.hpp"
#include "iso20022/xsd.hpp"

using namespace iso20022;

#define REQUIRE_CODE(expr, expected)                                             \
    REQUIRE_THROWS_MATCHES((expr), Error, Catch::Matchers::Predicate<Error>(     \
        [](const Error& e) { return e.code == (expected); }, expected))

namespace {
std::string slurp(const std::string& rel) {
    std::ifstream in(std::string(LAB_DIR) + "/" + rel, std::ios::binary);
    REQUIRE(in);
    std::ostringstream os;
    os << in.rdbuf();
    return os.str();
}
std::string swap(std::string s, const std::string& from, const std::string& to) {
    const auto p = s.find(from);
    REQUIRE(p != std::string::npos);
    return s.replace(p, from.size(), to);
}
const std::string kXsd = std::string(LAB_DIR) + "/xsd/TEACHING_SUBSET_pacs.008.001.08.xsd";
const std::string kUetr = "00000000-0000-4000-8000-000000000001";
std::string sample() { return slurp("samples/pacs008_envelope.xml"); }
const xmlNode* document_of(const XmlDoc& d) {
    for (const xmlNode* c = root_of(d)->children; c; c = c->next)
        if (c->type == XML_ELEMENT_NODE && name_of(c) == "Document") return c;
    FAIL("no Document");
    return nullptr;
}
}  // namespace

TEST_CASE("money is exact and per currency") {
    CHECK(parse_money("1250.75", "EUR").minor == 125075);
    CHECK(parse_money("0.1", "USD").minor + parse_money("0.2", "USD").minor == 30);
    CHECK(parse_money("500", "JPY").minor == 500);
    CHECK(parse_money("1.234", "KWD").minor == 1234);
    CHECK(format_amount({5, "USD"}) == "0.05");
    CHECK(format_amount({500, "JPY"}) == "500");
    CHECK(parse_money("9999999999999999.99", "USD").minor == 999999999999999999LL);
}

TEST_CASE("adversarial amounts are refused") {
    for (const char* bad : {"", "1,50", "1.234,56", "1,234.56", " 1.00", "1.00 ", "+1", "-1", "1e3",
                            ".5", "5.", "1..0", "1.0.0", "NaN", "0x10", "\xEF\xBC\x91"})
        CHECK_THROWS_AS(parse_money(bad, "EUR"), Error);
    REQUIRE_CODE(parse_money("1.001", "EUR"), "AMT_DECIMALS");
    REQUIRE_CODE(parse_money("1.000", "EUR"), "AMT_DECIMALS");
    REQUIRE_CODE(parse_money("1.0", "JPY"), "AMT_DECIMALS");
    REQUIRE_CODE(parse_money("9999999999999999999", "JPY"), "AMT_OVERFLOW");
    REQUIRE_CODE(parse_money("1.00", "ZZZ"), "CCY_UNKNOWN");
}

TEST_CASE("pacs.008 sample parses, validates and round trips") {
    const auto m = parse_pacs008(sample());
    CHECK(m.tx.uetr == kUetr);
    CHECK(m.tx.amount == Money{125075, "EUR"});
    CHECK(m.tx.creditor.name == "Fictitious Creditor & Sons Ltd");
    CHECK(m.tx.remittance == "Invoice 000123 <synthetic>");
    CHECK(business_validate(m, AddressPolicy::StructuredOrHybrid).empty());
    const XmlDoc d = safe_parse(sample());
    CHECK_NOTHROW(validate_xsd(document_of(d), kXsd));
    const std::string rebuilt = build_pacs008(m.header, m.tx);
    const XmlDoc d2 = safe_parse(rebuilt);
    CHECK_NOTHROW(validate_xsd(document_of(d2), kXsd));
    const auto again = parse_pacs008(rebuilt);
    CHECK(again.tx.amount == m.tx.amount);
    CHECK(again.tx.creditor.name == m.tx.creditor.name);
}

TEST_CASE("bad pacs.008 fails closed") {
    const std::string s = sample();
    REQUIRE_CODE(parse_pacs008(swap(s, "1250.75", "1250,75")), "AMT_FORMAT");
    REQUIRE_CODE(parse_pacs008(swap(s, "1250.75", "12<b/>50")), "XML_CONTENT");
    REQUIRE_CODE(parse_pacs008(swap(s, "1250.75", "1250.755")), "AMT_DECIMALS");
    REQUIRE_CODE(parse_pacs008(swap(s, "<ChrgBr>", "<IntrBkSttlmAmt Ccy=\"EUR\">1</IntrBkSttlmAmt><ChrgBr>")),
                 "XML_AMBIGUOUS");
    REQUIRE_CODE(parse_pacs008(swap(s, "pacs.008.001.08</Msg", "pacs.008.001.10</Msg")), "MSG_TYPE");
    REQUIRE_CODE(parse_pacs008(swap(s, "xsd:pacs.008.001.08\"", "xsd:pacs.008.001.10\"")), "MSG_TYPE");
    REQUIRE_CODE(parse_pacs008(swap(s, "<NbOfTxs>1<", "<NbOfTxs>2<")), "MSG_COUNT");
}

TEST_CASE("truncation at every byte is refused") {
    const std::string s = sample();
    const std::size_t last = s.rfind('>');  // only the final newline is dispensable
    for (std::size_t n = 0; n <= last; ++n) REQUIRE_THROWS_AS(parse_pacs008(s.substr(0, n)), Error);
}

TEST_CASE("XXE, billion laughs and encoding tricks are refused") {
    const std::string xxe =
        "<?xml version=\"1.0\"?><!DOCTYPE d [<!ENTITY x SYSTEM \"file:///etc/passwd\">]><d>&x;</d>";
    REQUIRE_CODE(safe_parse(xxe), "XML_DTD");
    REQUIRE_CODE(safe_parse("<!DOCTYPE d SYSTEM \"http://example.invalid/e.dtd\"><d/>"), "XML_DTD");
    std::string laughs = "<?xml version=\"1.0\"?><!DOCTYPE l [<!ENTITY a \"ha\">";
    laughs += "<!ENTITY b \"&a;&a;&a;&a;&a;&a;&a;&a;\"><!ENTITY c \"&b;&b;&b;&b;&b;&b;\">]><l>&c;</l>";
    REQUIRE_CODE(safe_parse(laughs), "XML_DTD");
    std::string utf16 = "\xFF\xFE";
    for (char c : xxe) { utf16 += c; utf16 += '\0'; }
    REQUIRE_CODE(safe_parse(utf16), "XML_ENCODING");
    REQUIRE_CODE(safe_parse("<?xml version=\"1.0\" encoding=\"UTF-7\"?><d/>"), "XML_ENCODING");
    REQUIRE_CODE(safe_parse("<d>&undefined;</d>"), "XML_MALFORMED");
    REQUIRE_CODE(safe_parse("<d a=\"1\" a=\"2\"/>"), "XML_MALFORMED");
    REQUIRE_CODE(safe_parse("<d/>", 2), "XML_SIZE");
    std::string deep;
    for (int i = 0; i < 10000; ++i) deep += "<a>";
    for (int i = 0; i < 10000; ++i) deep += "</a>";
    REQUIRE_CODE(safe_parse(deep), "XML_MALFORMED");  // libxml2 depth limit (no HUGE)
}

TEST_CASE("XSD teaching subset rejects structural errors") {
    for (const auto& [from, to] : {std::pair<std::string, std::string>{"<ChrgBr>SHAR", "<ChrgBr>NONE"},
                                   {"<IntrBkSttlmDt>2027-01-15", "<IntrBkSttlmDt>15/01/2027"},
                                   {"Ccy=\"EUR\"", "Ccy=\"eur\""},
                                   {"<ChrgBr>SHAR</ChrgBr>", ""}}) {
        const XmlDoc d = safe_parse(swap(sample(), from, to));
        REQUIRE_CODE(validate_xsd(document_of(d), kXsd), "XSD_INVALID");
    }
}

TEST_CASE("check digits and identifiers") {
    CHECK(valid_iban("DE09000000000000000001"));
    CHECK(valid_iban("GB02ZZZZ00000000000002"));
    CHECK_FALSE(valid_iban("DE08000000000000000001"));  // wrong check digits
    CHECK_FALSE(valid_iban("DE09000000000000000010"));  // transposed digits
    CHECK_FALSE(valid_iban("DE09 0000 0000 0000 0000 01"));
    CHECK_FALSE(valid_iban("ZZ09000000000000000001"));  // unknown country
    CHECK(iban_with_check_digits("DE", "000000000000000001") == "DE09000000000000000001");
    CHECK(valid_bic("ZZZADE00XXX"));
    CHECK_FALSE(valid_bic("zzzade00"));
    CHECK_FALSE(valid_bic("ZZZADE00X"));
    CHECK(valid_lei("ZZZZ00SYNTHETIC00133"));
    CHECK_FALSE(valid_lei("ZZZZ00SYNTHETIC00134"));
    CHECK(lei_with_check_digits("ZZZZ00SYNTHETIC002") == "ZZZZ00SYNTHETIC00230");
    CHECK(valid_isin("ZZSYNTH00015"));
    CHECK_FALSE(valid_isin("ZZSYNTH00016"));
    CHECK(valid_uetr(kUetr));
    CHECK_FALSE(valid_uetr("00000000-0000-1000-8000-000000000001"));  // not version 4
    CHECK_FALSE(valid_uetr("00000000-0000-4000-C000-000000000001"));
    CHECK_FALSE(valid_reference("/LEADING"));
    CHECK_FALSE(valid_reference("A//B"));
    CHECK_FALSE(valid_reference("A&B"));
    CHECK_FALSE(valid_reference(std::string(36, 'A')));
    CHECK(valid_text("S\xC3\xA3o", 3));             // 3 characters, 4 bytes
    CHECK_FALSE(valid_text("\xC0\xAF", 10));        // overlong
    CHECK_FALSE(valid_text("a\x01", 10));
    CHECK_FALSE(valid_text("\xED\xA0\x80", 10));    // surrogate
}

TEST_CASE("address policy") {
    PostalAddress s{"Example Street", "1", "", "Exampletown", "DE", {}};
    PostalAddress h{"", "", "", "Exampletown", "DE", {"Floor 2"}};
    PostalAddress u{"", "", "", "", "", {"1 Example Street Exampletown"}};
    PostalAddress three{"", "", "", "Exampletown", "DE", {"a", "b", "c"}};
    CHECK(classify(s) == AddressKind::Structured);
    CHECK(classify(h) == AddressKind::Hybrid);
    CHECK(classify(u) == AddressKind::Unstructured);
    CHECK(classify(three) == AddressKind::Invalid);
    CHECK(address_allowed(u, AddressPolicy::AllowUnstructured));
    CHECK_FALSE(address_allowed(u, AddressPolicy::StructuredOrHybrid));
}

TEST_CASE("builders escape markup and refuse unrepresentable input") {
    auto m = parse_pacs008(sample());
    m.tx.creditor.name = "A<Nm>&\"'</Nm>";
    const std::string xml = build_pacs008(m.header, m.tx);
    CHECK(xml.find("A&lt;Nm&gt;") != std::string::npos);
    CHECK(parse_pacs008(xml).tx.creditor.name == m.tx.creditor.name);
    m.tx.creditor.name = std::string("bad\x02name");
    REQUIRE_CODE(build_pacs008(m.header, m.tx), "FIELD_INVALID");
    m.tx.creditor.name = std::string("nul\0name", 8);
    REQUIRE_CODE(build_pacs008(m.header, m.tx), "FIELD_INVALID");
}

TEST_CASE("pain.001 control sum, count and duplicate UETR") {
    const auto t = parse_pacs008(sample()).tx;
    auto t2 = t;
    REQUIRE_CODE(build_pain001("B1", t.created, "2027-01-18", {t, t2}), "UETR_DUPLICATE");
    t2.uetr = "00000000-0000-4000-8000-000000000002";
    const std::string xml = build_pain001("B1", t.created, "2027-01-18", {t, t2});
    CHECK_NOTHROW(check_pain001_totals(xml));
    CHECK(xml.find("<CtrlSum>2501.5</CtrlSum>") != std::string::npos);
    REQUIRE_CODE(check_pain001_totals(swap(xml, "2501.5<", "2501.49<")), "CTRLSUM_MISMATCH");
    REQUIRE_CODE(check_pain001_totals(swap(xml, "<NbOfTxs>2", "<NbOfTxs>3")), "NBOFTXS_MISMATCH");
    REQUIRE_CODE(check_pain001_totals(swap(xml, "000000000002</UETR>", "000000000001</UETR>")),
                 "UETR_DUPLICATE");
}

TEST_CASE("status machine: idempotency and ordering") {
    const Money amt{125075, "EUR"};
    auto sts = [](const char* id, Status s) {
        return Event{"ZZZBGB00XXX", id, kUetr, Kind::StatusReport, s, {}};
    };
    auto ret = [](const char* id, std::int64_t v) {
        return Event{"ZZZBGB00XXX", id, kUetr, Kind::Return, {}, {v, "EUR"}};
    };
    PaymentBook b;
    CHECK(b.apply(sts("S1", Status::ACSP)) == Outcome::Parked);  // before the pacs.008
    CHECK(b.open(kUetr, amt) == Outcome::Applied);
    CHECK(b.open(kUetr, amt) == Outcome::Duplicate);
    CHECK(b.open(kUetr, {1, "EUR"}) == Outcome::Conflict);  // duplicate UETR, other content
    CHECK(b.apply(ret("R1", 100000)) == Outcome::Parked);
    CHECK(b.at(kUetr).status == Status::ACSP);              // parked status was replayed
    CHECK(b.apply(sts("S2", Status::ACSC)) == Outcome::Applied);
    CHECK(b.at(kUetr).returned_minor == 100000);
    CHECK(b.parked() == 0);
    CHECK(b.apply(sts("S2", Status::ACSC)) == Outcome::Duplicate);
    CHECK(b.apply(sts("S2", Status::RJCT)) == Outcome::Conflict);  // reused message id
    CHECK(b.apply(sts("S3", Status::ACTC)) == Outcome::Stale);
    CHECK(b.apply(sts("S4", Status::RJCT)) == Outcome::Conflict);  // reject after settlement
    CHECK(b.apply(ret("R2", 25076)) == Outcome::Refused);          // over-return
    CHECK(b.apply(ret("R3", 25075)) == Outcome::Applied);
    CHECK(b.at(kUetr).status == Status::ACSC);
}

TEST_CASE("status machine: recall before and after settlement") {
    auto ev = [](const char* id, Kind k, Status s = Status::RCVD) {
        return Event{"ZZZBGB00XXX", id, kUetr, k, s, {}};
    };
    PaymentBook b;
    REQUIRE(b.open(kUetr, {100, "EUR"}) == Outcome::Applied);
    CHECK(b.apply(ev("A", Kind::CancelAccepted)) == Outcome::Parked);  // camt.029 overtook camt.056
    CHECK(b.apply(ev("C", Kind::CancelRequest)) == Outcome::Applied);
    CHECK(b.at(kUetr).status == Status::CANCELLED);
    CHECK(b.apply(ev("S", Kind::StatusReport, Status::ACSC)) == Outcome::Conflict);

    PaymentBook c;
    REQUIRE(c.open(kUetr, {100, "EUR"}) == Outcome::Applied);
    c.apply(ev("S", Kind::StatusReport, Status::ACSC));
    c.apply(ev("C", Kind::CancelRequest));
    CHECK(c.apply(ev("A", Kind::CancelAccepted)) == Outcome::Applied);
    CHECK(c.at(kUetr).status == Status::ACSC);  // money moved; wait for pacs.004
    CHECK(c.apply(ev("B", Kind::CancelRefused)) == Outcome::Conflict);
}

TEST_CASE("status machine: a parked contradiction is kept, not dropped") {
    PaymentBook b;
    CHECK(b.apply({"ZZZBGB00XXX", "R9", kUetr, Kind::Return, {}, {999, "EUR"}}) == Outcome::Parked);
    REQUIRE(b.open(kUetr, {100, "EUR"}) == Outcome::Applied);
    CHECK(b.apply({"ZZZBGB00XXX", "S9", kUetr, Kind::StatusReport, Status::ACSC, {}}) ==
          Outcome::Applied);
    CHECK(b.exceptions().size() == 1);  // over-return, found on replay
    CHECK(b.at(kUetr).returned_minor == 0);
}

TEST_CASE("pacs.002 parsing never assumes success") {
    const std::string s = slurp("samples/pacs002.xml");
    CHECK(parse_pacs002(s, "X").status == Status::ACSC);
    REQUIRE_CODE(parse_pacs002(swap(s, ">ACSC<", ">OKAY<"), "X"), "STATUS_UNKNOWN");
}

TEST_CASE("camt.053 reconciliation") {
    const std::string x = slurp("samples/camt053.xml");
    const Statement s = parse_camt053(x);
    CHECK(s.entries.size() == 4);  // the pending entry is ignored
    const auto r = reconcile(s, {{"L1", {125075, "EUR"}, false, kUetr, ""},
                                 {"L2", {30000, "EUR"}, true, "", "RCPT-77"},
                                 {"L3", {50001, "EUR"}, true,
                                  "00000000-0000-4000-8000-000000000005", ""}});
    CHECK(r.matched.size() == 2);
    CHECK(r.amount_breaks == std::vector<std::string>{"L3"});
    CHECK(r.only_in_bank == std::vector<std::string>{"BANKREF-3"});
    CHECK(r.only_in_ledger.empty());
    REQUIRE_CODE(parse_camt053(swap(x, ">300.00<", ">300.01<")), "BALANCE_BREAK");
    const auto from = x.find("<Ntry>"), to = x.find("</Ntry>") + 7;
    REQUIRE_CODE(parse_camt053(std::string(x).erase(from, to - from)), "BALANCE_BREAK");
    REQUIRE_CODE(parse_camt053(x.substr(0, x.size() / 2)), "XML_MALFORMED");
    Statement dup = s;
    dup.entries.push_back(s.entries[0]);
    REQUIRE_CODE(reconcile(dup, {}), "DUPLICATE_ENTRY");
}

TEST_CASE("ISO 8583 mapping masks the PAN and reports loss") {
    const std::string w = slurp("samples/iso8583_0200.txt");
    const auto r = map_card_message(unpack8583(w), 2027);
    CHECK(r.tx.masked_pan == "************0006");
    CHECK(r.tx.amount == Money{12550, "BRL"});
    CHECK(r.tx.date_time == "2027-01-15T10:30:00Z");
    const std::string xml = to_cain_like_xml(r.tx);
    CHECK(xml.find("999999000000") == std::string::npos);
    bool dropped = false;
    for (const auto& l : r.losses) dropped |= l.rfind("DE3: NOT MAPPED", 0) == 0;
    CHECK(dropped);
    for (std::size_t n = 0; n < w.size(); ++n) REQUIRE_THROWS_AS(unpack8583(w.substr(0, n)), Error);
    REQUIRE_CODE(unpack8583(w + "0"), "ISO8583_TRAILING");
    try {
        unpack8583(w.substr(0, 30));
        FAIL("accepted");
    } catch (const Error& e) {
        CHECK(std::string(e.what()).find("999999") == std::string::npos);
    }
}

TEST_CASE("securities and reporting examples") {
    const std::string x = slurp("samples/sese025_simplified.xml");
    const auto s = parse_sese025(x);
    CHECK(s.quantity == 1000);
    CHECK(s.amount == Money{2540000, "EUR"});
    REQUIRE_CODE(parse_sese025(swap(x, "ZZSYNTH00015", "ZZSYNTH00016")), "ISIN");
    REQUIRE_CODE(parse_sese025(swap(x, ">DBIT<", ">CRDT<")), "DVP");
    REQUIRE_CODE(parse_sese025(swap(x, ">APMT<", ">FREE<")), "DVP");
    DerivativeReport d{"ZZZZ00SYNTHETIC00133TRADE0001", "ZZZZ00SYNTHETIC00133",
                       "ZZZZ00SYNTHETIC00230", "NEWT", "2027-01-15T10:30:00Z", {100, "USD"}};
    CHECK(build_derivative_report(d).find("UnqTxIdr") != std::string::npos);
    d.other_lei = d.reporting_lei;
    REQUIRE_CODE(build_derivative_report(d), "LEI");
}

TEST_CASE("review regressions: balances, entry status, matching, dates, namespaces") {
    const std::string x = slurp("samples/camt053.xml");
    REQUIRE_CODE(parse_camt053(swap(x, "<Ntry>",
        "<Bal><Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp><Amt Ccy=\"EUR\">5</Amt>"
        "<CdtDbtInd>CRDT</CdtDbtInd></Bal><Ntry>")), "BAL_DUPLICATE");
    REQUIRE_CODE(parse_camt053(swap(x, "<Cd>PDNG<", "<Cd>XXXX<")), "NTRY_STATUS");

    Statement st;
    st.entries = {{{500, "EUR"}, true, kUetr, "", "B1"}, {{700, "EUR"}, true, kUetr, "", "B2"}};
    const auto r = reconcile(st, {{"L0", {600, "EUR"}, true, kUetr, ""},
                                  {"L1", {700, "EUR"}, true, kUetr, ""}});
    CHECK(r.matched == std::vector<std::pair<std::string, std::string>>{{"L1", "B2"}});
    CHECK(r.amount_breaks == std::vector<std::string>{"L0"});

    PaymentBook b;
    REQUIRE(b.open(kUetr, {100, "EUR"}) == Outcome::Applied);
    b.apply({"S", "c", kUetr, Kind::CancelRequest, {}, {}});
    b.apply({"S", "r", kUetr, Kind::StatusReport, Status::RJCT, {}});
    b.apply({"S", "a", kUetr, Kind::CancelAccepted, {}, {}});
    CHECK(b.at(kUetr).status == Status::RJCT);
    CHECK(b.apply({"A|B", "C", kUetr, Kind::CancelRefused, {}, {}}) !=
          b.apply({"A", "B|C", kUetr, Kind::CancelRequest, {}, {}}));

    const std::string w = slurp("samples/iso8583_0200.txt");
    REQUIRE_CODE(map_card_message(unpack8583(swap(w, "0115103000", "0230103000")), 2027),
                 "ISO8583_DE7");
    REQUIRE_CODE(safe_parse("<x:d/>"), "XML_MALFORMED");
    REQUIRE_CODE(safe_parse("<d xmlns:a=\"u\" xmlns:b=\"u\" a:k=\"1\" b:k=\"2\"/>"), "XML_MALFORMED");

    const std::string empty = "<Document xmlns=\"" + std::string(kNsPain001) +
        "\"><CstmrCdtTrfInitn><GrpHdr><NbOfTxs>0</NbOfTxs><CtrlSum>0</CtrlSum></GrpHdr>"
        "</CstmrCdtTrfInitn></Document>";
    REQUIRE_CODE(check_pain001_totals(empty), "NO_TRANSACTION");
}

// Not a substitute for coverage-guided fuzzing: a cheap, repeatable smoke test.
TEST_CASE("random mutations only ever produce Error or a parsed result") {
    std::mt19937 rng(20022);
    const std::vector<std::string> seeds{sample(), slurp("samples/camt053.xml"),
        slurp("samples/pacs002.xml"), slurp("samples/sese025_simplified.xml"),
        slurp("samples/iso8583_0200.txt")};
    int accepted = 0, refused = 0;
    for (int i = 0; i < 20000; ++i) {
        const std::size_t which = rng() % seeds.size();
        std::string s = seeds[which];
        for (unsigned k = rng() % 4 + 1; k > 0; --k) {
            const std::size_t pos = rng() % s.size();
            switch (rng() % 3) {
                case 0: s[pos] = static_cast<char>(rng() % 256); break;
                case 1: s.erase(pos, rng() % 8 + 1); break;
                default: s.insert(pos, s.substr(rng() % s.size(), rng() % 32)); break;
            }
            if (s.empty()) s = "<";
        }
        try {
            switch (which) {
                case 0: parse_pacs008(s); break;
                case 1: parse_camt053(s); break;
                case 2: parse_pacs002(s, "X"); break;
                case 3: parse_sese025(s); break;
                default: map_card_message(unpack8583(s), 2027); break;
            }
            ++accepted;
        } catch (const Error&) {
            ++refused;
        }  // any other exception or a crash fails the test
    }
    CHECK(accepted + refused == 20000);
    WARN("mutations accepted=" << accepted << " refused=" << refused);
}
