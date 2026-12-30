// BUSINESS VALIDATION beyond XSD.
// How to use: run after schema validation and before accepting or releasing a payment.
// Where it applies: payment hubs, onboarding, static data, regulatory reporting.
// A passing check digit proves the string is well formed, NOT that the account exists.
#include "iso20022/validate.hpp"

#include <algorithm>
#include <array>
#include <utility>

#include "iso20022/error.hpp"

namespace iso20022 {
namespace {
bool upper(char c) { return c >= 'A' && c <= 'Z'; }
bool digit(char c) { return c >= '0' && c <= '9'; }
bool upnum(char c) { return upper(c) || digit(c); }
bool hex(char c) { return digit(c) || (c >= 'a' && c <= 'f'); }
template <class P> bool every(std::string_view s, P p) { return std::all_of(s.begin(), s.end(), p); }
}  // namespace

// >>> excerpt:check_digits
// ISO 7064 MOD 97-10, one character at a time (no big integers): letters A..Z = 10..35.
static int mod97(std::string_view s) {
    int r = 0;
    for (char c : s) {
        if (digit(c)) r = (r * 10 + (c - '0')) % 97;
        else if (upper(c)) r = (r * 100 + (c - 'A' + 10)) % 97;
        else return -1;
    }
    return r;
}

bool valid_iban(std::string_view iban) {
    // Electronic format: no spaces, upper case. Length is fixed per country.
    static constexpr std::array<std::pair<std::string_view, std::size_t>, 8> kLengths{{
        {"DE", 22}, {"GB", 22}, {"FR", 27}, {"NL", 18}, {"ES", 24}, {"CH", 21},
        {"BR", 29}, {"BE", 16}}};  // subset of the SWIFT IBAN Registry
    if (iban.size() < 15 || iban.size() > 34) return false;
    if (!upper(iban[0]) || !upper(iban[1]) || !digit(iban[2]) || !digit(iban[3])) return false;
    const auto it = std::find_if(kLengths.begin(), kLengths.end(),
                                 [&](const auto& e) { return e.first == iban.substr(0, 2); });
    if (it == kLengths.end() || it->second != iban.size()) return false;  // unknown = refuse
    std::string rearranged(iban.substr(4));
    rearranged += iban.substr(0, 4);
    return mod97(rearranged) == 1;
}

// ISO 17442: 18 alphanumerics + 2 check digits, whole string MOD 97-10 == 1.
bool valid_lei(std::string_view lei) {
    return lei.size() == 20 && every(lei.substr(0, 18), upnum) &&
           every(lei.substr(18), digit) && mod97(lei) == 1;
}

static std::string two_digits(int v) {
    return {static_cast<char>('0' + v / 10), static_cast<char>('0' + v % 10)};
}

std::string iban_with_check_digits(std::string_view country, std::string_view bban) {
    std::string s(bban);
    s += country;
    s += "00";
    const int r = mod97(s);
    if (r < 0) throw Error("IBAN_CHARS", "invalid BBAN");
    return std::string(country) + two_digits(98 - r) + std::string(bban);
}

std::string lei_with_check_digits(std::string_view base18) {
    const int r = mod97(std::string(base18) + "00");
    if (base18.size() != 18 || r < 0) throw Error("LEI_CHARS", "invalid LEI base");
    return std::string(base18) + two_digits(98 - r);
}
// <<< excerpt:check_digits

// ISO 6166: expand letters to numbers, then Luhn.
bool valid_isin(std::string_view isin) {
    if (isin.size() != 12 || !upper(isin[0]) || !upper(isin[1]) || !digit(isin[11]) ||
        !every(isin.substr(2, 9), upnum))
        return false;
    std::string d;
    for (char c : isin) d += digit(c) ? std::string(1, c) : std::to_string(c - 'A' + 10);
    int sum = 0;
    bool dbl = false;
    for (auto it = d.rbegin(); it != d.rend(); ++it, dbl = !dbl) {
        int v = (*it - '0') * (dbl ? 2 : 1);
        sum += v > 9 ? v - 9 : v;
    }
    return sum % 10 == 0;
}

// >>> excerpt:identifiers
// Same shape as BICFIDec2014Identifier: 4 alphanum, 2 letters (country), 2 alphanum, [3].
bool valid_bic(std::string_view b) {
    return (b.size() == 8 || b.size() == 11) && every(b.substr(0, 4), upnum) &&
           every(b.substr(4, 2), upper) && every(b.substr(6), upnum);
}

// UETR: UUID version 4, lower case, variant 8/9/a/b.
bool valid_uetr(std::string_view u) {
    if (u.size() != 36) return false;
    for (std::size_t i = 0; i < u.size(); ++i) {
        const bool dash = i == 8 || i == 13 || i == 18 || i == 23;
        if (dash ? u[i] != '-' : !hex(u[i])) return false;
    }
    return u[14] == '4' && std::string_view("89ab").find(u[19]) != std::string_view::npos;
}

// Restricted "FIN X" set, used by CBPR+ for identifiers such as MsgId / EndToEndId.
bool valid_reference(std::string_view ref, std::size_t max_len) {
    static constexpr std::string_view kPunct = "/-?:().,'+ ";
    if (ref.empty() || ref.size() > max_len || ref.front() == '/' || ref.back() == '/' ||
        ref.find("//") != std::string_view::npos)
        return false;
    return every(ref, [](char c) {
        return upnum(c) || (c >= 'a' && c <= 'z') || kPunct.find(c) != std::string_view::npos;
    });
}

// Length is counted in characters, not bytes. Rejects malformed UTF-8 and controls.
bool valid_text(std::string_view s, std::size_t max_chars) {
    std::size_t chars = 0;
    for (std::size_t i = 0; i < s.size(); ++chars) {
        const auto c = static_cast<unsigned char>(s[i]);
        const std::size_t n = c < 0x80 ? 1 : (c >> 5) == 6 ? 2 : (c >> 4) == 14 ? 3
                              : (c >> 3) == 30 ? 4 : 0;
        if (n == 0 || i + n > s.size() || c < 0x20 || c == 0x7F) return false;
        unsigned cp = n == 1 ? c : c & (0x3F >> (n - 1));
        for (std::size_t k = 1; k < n; ++k) {
            const auto t = static_cast<unsigned char>(s[i + k]);
            if ((t & 0xC0) != 0x80) return false;
            cp = (cp << 6) | (t & 0x3F);
        }
        static constexpr unsigned kMin[] = {0, 0, 0x80, 0x800, 0x10000};
        if (cp < kMin[n] || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF) ||
            cp == 0xFFFE || cp == 0xFFFF)
            return false;
        i += n;
    }
    return chars >= 1 && chars <= max_chars;
}
// <<< excerpt:identifiers

// >>> excerpt:address
AddressKind classify(const PostalAddress& a) {
    if (a.empty()) return AddressKind::Absent;
    const bool anchored = !a.town.empty() && a.country.size() == 2 &&
                          upper(a.country[0]) && upper(a.country[1]);
    if (a.lines.empty()) return anchored ? AddressKind::Structured : AddressKind::Invalid;
    for (const auto& line : a.lines)
        if (!valid_text(line, 70)) return AddressKind::Invalid;
    if (anchored)  // hybrid: TwnNm + Ctry tagged, at most 2 AdrLine of 70 characters
        return a.lines.size() <= 2 ? AddressKind::Hybrid : AddressKind::Invalid;
    return a.lines.size() <= 7 ? AddressKind::Unstructured : AddressKind::Invalid;
}

bool address_allowed(const PostalAddress& a, AddressPolicy policy) {
    switch (classify(a)) {
        case AddressKind::Absent:  // whether an address is required depends on the role
        case AddressKind::Structured:
        case AddressKind::Hybrid: return true;
        case AddressKind::Unstructured: return policy == AddressPolicy::AllowUnstructured;
        case AddressKind::Invalid: return false;
    }
    return false;
}
// <<< excerpt:address

}  // namespace iso20022
