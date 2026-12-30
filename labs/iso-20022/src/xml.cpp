// HARDENED XML PARSING (libxml2).
// How to use: auto doc = safe_parse(bytes);  then one()/opt()/text_at().
// Where it applies: every inbound message from a counterparty, network or file drop.
#include "iso20022/xml.hpp"

#include <libxml/parser.h>

#include <algorithm>
#include <cctype>

#include "iso20022/error.hpp"

namespace iso20022 {

// >>> excerpt:safe_parse
static void precheck(std::string_view in, std::size_t max_bytes) {
    if (in.empty() || in.size() > max_bytes) throw Error("XML_SIZE", "empty or too large");
    // UTF-8 only. This also stops a DTD hidden in UTF-16/UTF-32 from the scan below.
    if (in.find('\0') != std::string_view::npos) throw Error("XML_ENCODING", "NUL byte");
    if (in.starts_with("\xEF\xBB\xBF")) in.remove_prefix(3);
    if (in.empty() || in.front() != '<') throw Error("XML_ENCODING", "not UTF-8 XML");
    if (in.starts_with("<?xml")) {
        std::string decl(in.substr(0, in.find("?>")));
        std::transform(decl.begin(), decl.end(), decl.begin(),
                       [](unsigned char c) { return std::tolower(c); });
        if (decl.find("encoding") != std::string::npos &&
            decl.find("\"utf-8\"") == std::string::npos &&
            decl.find("'utf-8'") == std::string::npos)
            throw Error("XML_ENCODING", "only UTF-8 is accepted");
    }
    // ISO 20022 never needs a DTD: refuse it outright (XXE, billion laughs).
    if (in.find("<!DOCTYPE") != std::string_view::npos ||
        in.find("<!ENTITY") != std::string_view::npos)
        throw Error("XML_DTD", "document type declarations are forbidden");
}

XmlDoc safe_parse(std::string_view bytes, std::size_t max_bytes) {
    precheck(bytes, max_bytes);
    // No XML_PARSE_NOENT, DTDLOAD, RECOVER or HUGE. NONET blocks network fetches.
    constexpr int kOptions = XML_PARSE_NONET | XML_PARSE_NOERROR | XML_PARSE_NOWARNING;
    std::unique_ptr<xmlParserCtxt, decltype(&xmlFreeParserCtxt)> ctxt(xmlNewParserCtxt(),
                                                                    &xmlFreeParserCtxt);
    if (!ctxt) throw Error("XML_INTERNAL", "no parser context");
    XmlDoc doc(xmlCtxtReadMemory(ctxt.get(), bytes.data(), static_cast<int>(bytes.size()),
                                 "inbound.xml", nullptr, kOptions));
    // libxml2 returns a tree even with namespace errors (undeclared prefix): refuse those too.
    if (!doc || !ctxt->nsWellFormed) throw Error("XML_MALFORMED", "not well formed or truncated");
    if (doc->intSubset || doc->extSubset) throw Error("XML_DTD", "DTD present");
    return doc;
}
// <<< excerpt:safe_parse

static std::string str(const xmlChar* s) {
    return s ? std::string(reinterpret_cast<const char*>(s)) : std::string();
}

const xmlNode* root_of(const XmlDoc& doc) {
    const xmlNode* r = xmlDocGetRootElement(doc.get());
    if (!r) throw Error("XML_MALFORMED", "no root element");
    return r;
}

std::string name_of(const xmlNode* n) { return str(n->name); }
std::string ns_of(const xmlNode* n) { return n->ns ? str(n->ns->href) : std::string(); }

std::vector<const xmlNode*> all(const xmlNode* parent, std::string_view name) {
    std::vector<const xmlNode*> out;
    const std::string ns = ns_of(parent);
    for (const xmlNode* c = parent->children; c; c = c->next)
        if (c->type == XML_ELEMENT_NODE && name_of(c) == name && ns_of(c) == ns)
            out.push_back(c);
    return out;
}

const xmlNode* opt(const xmlNode* from, std::string_view path) {
    while (from && !path.empty()) {
        const auto slash = path.find('/');
        const auto step = path.substr(0, slash);
        path = slash == std::string_view::npos ? std::string_view{} : path.substr(slash + 1);
        const auto found = all(from, step);
        if (found.size() > 1) throw Error("XML_AMBIGUOUS", "repeated " + std::string(step));
        from = found.empty() ? nullptr : found.front();
    }
    return from;
}

const xmlNode* one(const xmlNode* from, std::string_view path) {
    const xmlNode* n = opt(from, path);
    if (!n) throw Error("XML_MISSING", std::string(path));
    return n;
}

std::string text(const xmlNode* leaf) {
    std::string out;
    for (const xmlNode* c = leaf->children; c; c = c->next) {
        if (c->type == XML_TEXT_NODE || c->type == XML_CDATA_SECTION_NODE)
            out += str(c->content);
        else if (c->type != XML_COMMENT_NODE)
            throw Error("XML_CONTENT", "unexpected markup inside " + name_of(leaf));
    }
    if (out.empty()) throw Error("XML_EMPTY", name_of(leaf));
    return out;
}

std::string text_at(const xmlNode* from, std::string_view path) { return text(one(from, path)); }

std::string opt_text(const xmlNode* from, std::string_view path) {
    const xmlNode* n = opt(from, path);
    return n ? text(n) : std::string();
}

std::string attr(const xmlNode* n, const char* name) {
    xmlChar* v = xmlGetNoNsProp(n, reinterpret_cast<const xmlChar*>(name));
    if (!v) throw Error("XML_MISSING", "attribute " + std::string(name));
    std::string out = str(v);
    xmlFree(v);
    return out;
}

void require_root(const xmlNode* n, std::string_view name, std::string_view ns) {
    if (name_of(n) != name || ns_of(n) != ns)
        throw Error("MSG_TYPE", "expected " + std::string(name) + " in " + std::string(ns));
}

}  // namespace iso20022
