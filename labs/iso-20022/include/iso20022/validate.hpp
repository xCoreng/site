#pragma once
#include <string>
#include <string_view>
#include <vector>

namespace iso20022 {

bool valid_iban(std::string_view iban);
bool valid_bic(std::string_view bic);
bool valid_lei(std::string_view lei);
bool valid_isin(std::string_view isin);
bool valid_uetr(std::string_view uetr);
bool valid_reference(std::string_view ref, std::size_t max_len = 35);
bool valid_text(std::string_view utf8, std::size_t max_chars);
std::string iban_with_check_digits(std::string_view country, std::string_view bban);
std::string lei_with_check_digits(std::string_view base18);

struct PostalAddress {
    std::string street, building, postcode, town, country;
    std::vector<std::string> lines;  // AdrLine
    bool empty() const {
        return street.empty() && building.empty() && postcode.empty() && town.empty() &&
               country.empty() && lines.empty();
    }
};

enum class AddressKind { Absent, Structured, Hybrid, Unstructured, Invalid };
// Which forms an originator may send is a policy that changes with the rulebook.
enum class AddressPolicy { AllowUnstructured, StructuredOrHybrid };

AddressKind classify(const PostalAddress& a);
bool address_allowed(const PostalAddress& a, AddressPolicy policy);

}  // namespace iso20022
