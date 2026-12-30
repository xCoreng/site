// Runs every example against the synthetic samples.  Usage: demo <lab-directory>
#include <fstream>
#include <iostream>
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

static std::string slurp(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) throw Error("IO", "cannot open " + path);
    std::ostringstream os;
    os << in.rdbuf();
    return os.str();
}

int main(int argc, char** argv) try {
    const std::string lab = argc > 1 ? argv[1] : ".";
    const std::string raw = slurp(lab + "/samples/pacs008_envelope.xml");

    const Pacs008Message m = parse_pacs008(raw);
    std::cout << "== 1. pacs.008 ==\nUETR " << m.tx.uetr << "\namount " << format_amount(m.tx.amount)
              << ' ' << m.tx.amount.ccy << " (" << m.tx.amount.minor << " minor units)\n"
              << "debtor " << m.tx.debtor.name << " / " << m.tx.debtor.iban << "\ncreditor "
              << m.tx.creditor.name << " / " << m.tx.creditor.iban << '\n';

    std::cout << "== 3. XSD (teaching subset) ==\n";
    const XmlDoc doc = safe_parse(raw);
    for (const xmlNode* c = root_of(doc)->children; c; c = c->next)
        if (c->type == XML_ELEMENT_NODE && name_of(c) == "Document") {
            validate_xsd(c, lab + "/xsd/TEACHING_SUBSET_pacs.008.001.08.xsd");
            std::cout << "valid\n";
        }

    std::cout << "== 4. business rules ==\n";
    for (auto policy : {AddressPolicy::AllowUnstructured, AddressPolicy::StructuredOrHybrid})
        std::cout << business_validate(m, policy).size() << " violations\n";

    std::cout << "== 2. pain.001 ==\n";
    CreditTransfer second = m.tx;
    second.uetr = "00000000-0000-4000-8000-000000000002";
    second.end_to_end_id = "INV-2027-000124";
    second.amount = parse_money("0.25", "EUR");
    second.remittance = "R&D <phase 1> \"urgent\"";
    const std::string pain = build_pain001("SYN-BATCH-01", m.tx.created, "2027-01-18", {m.tx, second});
    check_pain001_totals(pain);
    std::cout << pain.substr(0, pain.find("<PmtInf>")) << "  ... (" << pain.size() << " bytes)\n"
              << pain.substr(pain.rfind("<RmtInf>"), 90) << "\n...\n";
    std::cout << "rebuilt pacs.008 parses back: "
              << (parse_pacs008(build_pacs008(m.header, m.tx)).tx.amount == m.tx.amount) << '\n';

    std::cout << "== 5. status machine ==\n";
    PaymentBook book;
    auto show = [](const char* what, Outcome o) {
        static constexpr const char* kName[] = {"Applied", "Duplicate", "Stale",
                                                "Parked",  "Conflict",  "Refused"};
        std::cout << what << " -> " << kName[static_cast<int>(o)] << '\n';
    };
    show("pacs.008", book.open(m.tx.uetr, m.tx.amount));
    Event ret{"ZZZBGB00XXX", "RTR-1", m.tx.uetr, Kind::Return, {}, parse_money("1250.75", "EUR")};
    show("pacs.004 (early)", book.apply(ret));
    const Event sts = parse_pacs002(slurp(lab + "/samples/pacs002.xml"), "ZZZBGB00XXX");
    show("pacs.002 ACSC", book.apply(sts));
    show("pacs.002 ACSC again", book.apply(sts));
    show("late ACSP", book.apply({"ZZZBGB00XXX", "STS-0", m.tx.uetr, Kind::StatusReport,
                                  Status::ACSP, {}}));
    std::cout << "returned " << book.at(m.tx.uetr).returned_minor << ", parked " << book.parked() << '\n';

    std::cout << "== 6. camt.053 ==\n";
    const Statement st = parse_camt053(slurp(lab + "/samples/camt053.xml"));
    const std::vector<LedgerItem> ledger{
        {"L1", parse_money("1250.75", "EUR"), false, m.tx.uetr, "INV-2027-000123"},
        {"L2", parse_money("300.00", "EUR"), true, "", "RCPT-77"},
        {"L3", parse_money("500.01", "EUR"), true, "00000000-0000-4000-8000-000000000005", "RCPT-78"},
        {"L4", parse_money("42.00", "EUR"), true, "", "RCPT-99"}};
    const Reconciliation r = reconcile(st, ledger);
    for (const auto& [l, b] : r.matched) std::cout << "matched " << l << " = " << b << '\n';
    for (const auto& x : r.amount_breaks) std::cout << "amount break " << x << '\n';
    for (const auto& x : r.only_in_bank) std::cout << "only in bank " << x << '\n';
    for (const auto& x : r.only_in_ledger) std::cout << "only in ledger " << x << '\n';

    std::cout << "== 7. ISO 8583 ==\n";
    std::string wire = slurp(lab + "/samples/iso8583_0200.txt");
    const MappingResult map = map_card_message(unpack8583(wire), 2027);
    std::cout << to_cain_like_xml(map.tx);
    for (const auto& l : map.losses) std::cout << "LOSS " << l << '\n';

    std::cout << "== 8. securities and reporting (simplified) ==\n";
    const auto s = parse_sese025(slurp(lab + "/samples/sese025_simplified.xml"));
    std::cout << s.movement << ' ' << s.quantity << ' ' << s.isin << " against "
              << format_amount(s.amount) << ' ' << s.amount.ccy << " on " << s.settlement_date << '\n';
    std::cout << build_derivative_report({"ZZZZ00SYNTHETIC00133TRADE0001", "ZZZZ00SYNTHETIC00133",
                                          "ZZZZ00SYNTHETIC00230", "NEWT", "2027-01-15T10:30:00Z",
                                          parse_money("1000000.00", "USD")});
    return 0;
} catch (const std::exception& e) {
    std::cerr << "FAILED: " << e.what() << '\n';
    return 1;
}
