// SCHEMA VALIDATION (libxml2 XSD 1.0).
// How to use: validate_xsd(documentNode, "path/to/schema.xsd").
// Where it applies: first gate after parsing. In production use the schema published for
// your scheme's usage guideline; the XSD shipped here is a TEACHING SUBSET only.
#include "iso20022/xsd.hpp"

#include <libxml/parser.h>
#include <libxml/xmlschemas.h>

#include <cstdarg>
#include <cstdio>

#include "iso20022/error.hpp"

namespace iso20022 {

// >>> excerpt:xsd
static void collect(void* ctx, const char* fmt, ...) {
    char line[512];
    va_list args;
    va_start(args, fmt);
    std::vsnprintf(line, sizeof line, fmt, args);
    va_end(args);
    auto* out = static_cast<std::string*>(ctx);
    if (out->size() < 2000) *out += line;  // bounded: input controls the message size
}

void validate_xsd(const xmlNode* element, const std::string& xsd_path) {
    // The schema path is configuration. NEVER follow xsi:schemaLocation from the message.
    std::unique_ptr<xmlSchemaParserCtxt, decltype(&xmlSchemaFreeParserCtxt)> pctx(
        xmlSchemaNewParserCtxt(xsd_path.c_str()), &xmlSchemaFreeParserCtxt);
    if (!pctx) throw Error("XSD_LOAD", xsd_path);
    std::unique_ptr<xmlSchema, decltype(&xmlSchemaFree)> schema(
        xmlSchemaParse(pctx.get()), &xmlSchemaFree);  // cache this object in real services
    if (!schema) throw Error("XSD_LOAD", xsd_path);

    // Validate a detached copy so the envelope around it is not part of the schema.
    XmlDoc copy(xmlNewDoc(reinterpret_cast<const xmlChar*>("1.0")));
    xmlNode* root = copy ? xmlDocCopyNode(const_cast<xmlNode*>(element), copy.get(), 1) : nullptr;
    if (!root) throw Error("XSD_INTERNAL", "copy failed");
    xmlDocSetRootElement(copy.get(), root);
    xmlReconciliateNs(copy.get(), root);

    std::unique_ptr<xmlSchemaValidCtxt, decltype(&xmlSchemaFreeValidCtxt)> vctx(
        xmlSchemaNewValidCtxt(schema.get()), &xmlSchemaFreeValidCtxt);
    if (!vctx) throw Error("XSD_INTERNAL", "no validation context");
    std::string messages;
    xmlSchemaSetValidErrors(vctx.get(), collect, collect, &messages);
    // 0 = valid, >0 = invalid, <0 = internal error. Only 0 passes.
    if (xmlSchemaValidateDoc(vctx.get(), copy.get()) != 0) throw Error("XSD_INVALID", messages);
}
// <<< excerpt:xsd

}  // namespace iso20022
