// ISO 8583 -> canonical model -> "cain-like" XML, with data loss made explicit.
// How to use: auto r = map_card_message(unpack8583(wire), 2027); inspect r.losses.
// Where it applies: card acquirer/issuer modernisation, data lakes, fraud engines.
// Real ISO 8583 dialects (Visa, Mastercard, Amex, domestic) differ in encoding and fields
// and are confidential to each network. This wire format is an ASCII teaching profile:
// MTI(4) + primary bitmap(16 hex) + fields; DE2 is LLVAR, the others are fixed length.
#include "iso20022/card.hpp"

#include <pugixml.hpp>

#include <algorithm>
#include <cctype>
#include <chrono>
#include <sstream>

#include "iso20022/error.hpp"
#include "iso20022/validate.hpp"

namespace iso20022 {
namespace {
bool digits(std::string_view s) {
    return !s.empty() && std::all_of(s.begin(), s.end(), [](unsigned char c) { return std::isdigit(c); });
}
// Fixed lengths known to this profile. 2 = LLVAR (marked 0).
const std::map<int, int> kLength{{2, 0}, {3, 6}, {4, 12}, {7, 10}, {11, 6},
                                 {37, 12}, {41, 8}, {42, 15}, {49, 3}};
}  // namespace

// >>> excerpt:unpack8583
CardMessage unpack8583(std::string_view w) {
    // Error texts never echo field values: they could contain card data.
    auto take = [&w](std::size_t n) {
        if (w.size() < n) throw Error("ISO8583_TRUNCATED", "message ends early");
        const std::string_view v = w.substr(0, n);
        w.remove_prefix(n);
        return v;
    };
    CardMessage m;
    m.mti = take(4);
    if (!digits(m.mti)) throw Error("ISO8583_MTI", "not numeric");
    std::uint64_t bitmap = 0;
    for (char c : take(16)) {
        const int v = std::isdigit(static_cast<unsigned char>(c)) ? c - '0'
                      : (c >= 'A' && c <= 'F') ? c - 'A' + 10 : -1;
        if (v < 0) throw Error("ISO8583_BITMAP", "not upper-case hex");
        bitmap = (bitmap << 4) | static_cast<unsigned>(v);
    }
    for (int field = 1; field <= 64; ++field) {
        if (!(bitmap >> (64 - field) & 1U)) continue;
        const auto spec = kLength.find(field);
        // An unknown field has unknown length: nothing after it can be trusted.
        if (spec == kLength.end()) throw Error("ISO8583_FIELD", "DE" + std::to_string(field));
        std::size_t len = static_cast<std::size_t>(spec->second);
        if (len == 0) {
            const std::string_view ll = take(2);
            if (!digits(ll)) throw Error("ISO8583_LENGTH", "LLVAR prefix");
            len = static_cast<std::size_t>(std::stoi(std::string(ll)));
        }
        m.de[field] = take(len);
    }
    if (!w.empty()) throw Error("ISO8583_TRAILING", "unconsumed bytes");
    return m;
}
// <<< excerpt:unpack8583

std::string mask_pan(std::string_view pan) {
    if (pan.size() < 12 || pan.size() > 19 || !digits(pan)) throw Error("PAN_FORMAT", "invalid PAN");
    return std::string(pan.size() - 4, '*') + std::string(pan.substr(pan.size() - 4));
}

// >>> excerpt:map8583
MappingResult map_card_message(const CardMessage& m, int year) {
    if (m.mti != "0100" && m.mti != "0200") throw Error("ISO8583_MTI", "only 0100 / 0200");
    auto need = [&m](int n) -> const std::string& {
        const auto it = m.de.find(n);
        if (it == m.de.end()) throw Error("ISO8583_MISSING", "DE" + std::to_string(n));
        return it->second;
    };
    MappingResult r;
    r.tx.mti = m.mti;
    r.tx.masked_pan = mask_pan(need(2));
    r.losses.push_back("DE2: PAN masked; only the last 4 digits are kept (irreversible)");

    const std::string ccy = ccy_from_numeric(need(49));  // DE49 gives DE4 its exponent
    if (need(4).size() != 12 || !digits(need(4))) throw Error("ISO8583_DE4", "not n12");
    r.tx.amount = Money{std::stoll(need(4)), ccy};

    const std::string& d = need(7);  // MMDDhhmmss
    if (d.size() != 10 || !digits(d) || d.substr(0, 2) < "01" || d.substr(0, 2) > "12" ||
        d.substr(2, 2) < "01" || d.substr(2, 2) > "31" || d.substr(4, 2) > "23" ||
        d.substr(6, 2) > "59" || d.substr(8, 2) > "59")
        throw Error("ISO8583_DE7", "not a date/time");
    const std::chrono::year_month_day date{  // 30 February and friends are refused
        std::chrono::year{year},
        std::chrono::month{static_cast<unsigned>(std::stoi(d.substr(0, 2)))},
        std::chrono::day{static_cast<unsigned>(std::stoi(d.substr(2, 2)))}};
    if (!date.ok()) throw Error("ISO8583_DE7", "no such calendar date");
    r.tx.date_time = std::to_string(year) + "-" + d.substr(0, 2) + "-" + d.substr(2, 2) + "T" +
                     d.substr(4, 2) + ":" + d.substr(6, 2) + ":" + d.substr(8, 2) + "Z";
    r.losses.push_back("DE7: no year on the wire; year supplied by context, UTC assumed");

    r.tx.stan = need(11);
    r.tx.rrn = need(37);
    r.tx.terminal_id = need(41);
    r.tx.merchant_id = need(42);
    r.losses.push_back("DE11/DE37: matching keys, carried as proprietary references");
    for (const auto& [n, _] : m.de)
        if (n != 2 && n != 4 && n != 7 && n != 11 && n != 37 && n != 41 && n != 42 && n != 49)
            r.losses.push_back("DE" + std::to_string(n) + ": NOT MAPPED, dropped");
    return r;
}
// <<< excerpt:map8583

// Not a cain.001 instance and not schema valid: a readable view in a private namespace.
std::string to_cain_like_xml(const CanonicalCardTx& t) {
    pugi::xml_document doc;
    auto root = doc.append_child("CardAuthorisationView");
    root.append_attribute("xmlns") = "urn:example:teaching:cain-like";
    auto add = [&root](const char* tag, const std::string& v) {
        std::string trimmed = v.substr(0, v.find_last_not_of(' ') + 1);
        if (!valid_text(trimmed, 35)) throw Error("FIELD_INVALID", tag);
        auto n = root.append_child(tag);
        n.text().set(trimmed.c_str());
        return n;
    };
    add("SrcMsgTp", t.mti);
    add("MskdPAN", t.masked_pan);
    add("TxDtTm", t.date_time);
    add("Amt", format_amount(t.amount)).append_attribute("Ccy") = t.amount.ccy.c_str();
    add("SysTracNb", t.stan);
    add("RtrvlRefNb", t.rrn);
    add("TermnlId", t.terminal_id);
    add("MrchntId", t.merchant_id);
    std::ostringstream os;
    doc.save(os, "  ");
    return os.str();
}

}  // namespace iso20022
