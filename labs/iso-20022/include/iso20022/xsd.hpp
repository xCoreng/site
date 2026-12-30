#pragma once
#include <string>

#include "iso20022/xml.hpp"

namespace iso20022 {

// Validates the subtree rooted at `element` against the XSD file. Throws on any error.
void validate_xsd(const xmlNode* element, const std::string& xsd_path);

}  // namespace iso20022
