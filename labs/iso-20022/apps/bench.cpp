// Streaming versus DOM: sums every IntrBkSttlmAmt of a bulk message, exactly.
// Usage: bench <dom|reader|pugi|none> <transactions> <runs>
// One mode per process so that peak RSS is attributable. Raw parsers, no safety gate.
#include <libxml/parser.h>
#include <libxml/xmlreader.h>
#include <sys/resource.h>

#include <algorithm>
#include <chrono>
#include <cstring>
#include <iostream>
#include <pugixml.hpp>

#include "iso20022/money.hpp"
#include "iso20022/payments.hpp"
#include "iso20022/xml.hpp"

using namespace iso20022;

static std::string make_message(int n) {
    std::string s = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08\"><FIToFICstmrCdtTrf>"
        "<GrpHdr><MsgId>BENCH</MsgId></GrpHdr>";
    for (int i = 0; i < n; ++i)
        s += "<CdtTrfTxInf><PmtId><EndToEndId>E2E-" + std::to_string(i) + "</EndToEndId>"
             "<UETR>00000000-0000-4000-8000-000000000001</UETR></PmtId>"
             "<IntrBkSttlmAmt Ccy=\"EUR\">1250.75</IntrBkSttlmAmt><ChrgBr>SHAR</ChrgBr>"
             "<Dbtr><Nm>Synthetic Debtor GmbH</Nm></Dbtr><DbtrAcct><Id><IBAN>DE09000000000000000001"
             "</IBAN></Id></DbtrAcct><Cdtr><Nm>Fictitious Creditor Ltd</Nm></Cdtr><CdtrAcct><Id>"
             "<IBAN>GB02ZZZZ00000000000002</IBAN></Id></CdtrAcct></CdtTrfTxInf>\n";
    return s + "</FIToFICstmrCdtTrf></Document>";
}

static std::int64_t with_dom(const std::string& s) {
    XmlDoc doc(xmlReadMemory(s.data(), static_cast<int>(s.size()), "b.xml", nullptr, XML_PARSE_NONET));
    std::int64_t sum = 0;
    for (const xmlNode* tx : all(one(root_of(doc), "FIToFICstmrCdtTrf"), "CdtTrfTxInf")) {
        const xmlNode* a = one(tx, "IntrBkSttlmAmt");
        sum += parse_money(text(a), attr(a, "Ccy")).minor;
    }
    return sum;
}

// >>> excerpt:streaming
// Pull parser: one node at a time, memory does not grow with the number of transactions.
static std::int64_t with_reader(const std::string& s) {
    std::unique_ptr<xmlTextReader, decltype(&xmlFreeTextReader)> r(
        xmlReaderForMemory(s.data(), static_cast<int>(s.size()), "b.xml", nullptr, XML_PARSE_NONET),
        &xmlFreeTextReader);
    auto str = [](const xmlChar* p) { return std::string(p ? reinterpret_cast<const char*>(p) : ""); };
    std::int64_t sum = 0;
    int rc;
    while ((rc = xmlTextReaderRead(r.get())) == 1) {
        if (xmlTextReaderNodeType(r.get()) != XML_READER_TYPE_ELEMENT ||
            str(xmlTextReaderConstLocalName(r.get())) != "IntrBkSttlmAmt" ||
            str(xmlTextReaderConstNamespaceUri(r.get())) != kNsPacs008)
            continue;
        // Expand this one element: text split by comments or CDATA must be read whole.
        const xmlNode* amt = xmlTextReaderExpand(r.get());
        if (!amt) throw std::runtime_error("malformed or truncated");
        sum += parse_money(text(amt), attr(amt, "Ccy")).minor;
    }
    // A truncated file fails here, AFTER partial work: commit nothing before this check.
    if (rc != 0) throw std::runtime_error("malformed or truncated");
    return sum;
}
// <<< excerpt:streaming

static std::int64_t with_pugi(const std::string& s) {
    pugi::xml_document doc;
    if (!doc.load_buffer(s.data(), s.size())) throw std::runtime_error("parse");
    std::int64_t sum = 0;
    for (auto tx : doc.child("Document").child("FIToFICstmrCdtTrf").children("CdtTrfTxInf")) {
        auto a = tx.child("IntrBkSttlmAmt");
        sum += parse_money(a.child_value(), a.attribute("Ccy").value()).minor;
    }
    return sum;
}

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    const std::string mode = argv[1];
    const int n = std::stoi(argv[2]), runs = std::stoi(argv[3]);
    const std::string msg = make_message(n);
    std::vector<double> us;
    if (mode != "none") {
        const auto fn = mode == "dom" ? with_dom : mode == "reader" ? with_reader : with_pugi;
        // Small messages are timed in batches of 100 to stay well above clock resolution.
        const int batch = n < 100 ? 100 : 1;
        for (int i = -3; i < runs; ++i) {  // 3 warm-up iterations are discarded
            const auto t0 = std::chrono::steady_clock::now();
            for (int k = 0; k < batch; ++k)
                if (fn(msg) != 125075LL * n) return 1;
            const std::chrono::duration<double, std::micro> d = std::chrono::steady_clock::now() - t0;
            if (i >= 0) us.push_back(d.count() / batch);
        }
        std::sort(us.begin(), us.end());
    }
    rusage u{};
    getrusage(RUSAGE_SELF, &u);
    std::cout << mode << " tx=" << n << " bytes=" << msg.size() << " runs=" << us.size();
    if (!us.empty())
        std::cout << " median_us=" << us[us.size() / 2] << " min_us=" << us.front()
                  << " max_us=" << us.back()
                  << " MB_per_s=" << static_cast<double>(msg.size()) / us[us.size() / 2];
    std::cout << " peak_rss_kb=" << u.ru_maxrss << '\n';
}
