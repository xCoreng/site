#pragma once
#include <libxml/tree.h>

#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace iso20022 {

struct DocDeleter {
    void operator()(xmlDoc* d) const { xmlFreeDoc(d); }
};
using XmlDoc = std::unique_ptr<xmlDoc, DocDeleter>;

inline constexpr std::size_t kMaxMessageBytes = 8 * 1024 * 1024;

// Hardened parse of untrusted XML. Throws on anything doubtful.
XmlDoc safe_parse(std::string_view bytes, std::size_t max_bytes = kMaxMessageBytes);

// Navigation helpers. Paths are "A/B/C"; children must share the parent's namespace.
const xmlNode* root_of(const XmlDoc& doc);
std::string name_of(const xmlNode* n);
std::string ns_of(const xmlNode* n);
std::vector<const xmlNode*> all(const xmlNode* parent, std::string_view name);
const xmlNode* opt(const xmlNode* from, std::string_view path);  // 0 or 1, else throw
const xmlNode* one(const xmlNode* from, std::string_view path);  // exactly 1
std::string text(const xmlNode* leaf);
std::string text_at(const xmlNode* from, std::string_view path);
std::string opt_text(const xmlNode* from, std::string_view path);  // "" if absent
std::string attr(const xmlNode* n, const char* name);
void require_root(const xmlNode* n, std::string_view name, std::string_view ns);

}  // namespace iso20022
