#pragma once
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "iso20022/money.hpp"

namespace iso20022 {

struct CardMessage {
    std::string mti;
    std::map<int, std::string> de;  // data element number -> value
};

struct CanonicalCardTx {  // deliberately has NO field able to hold a full PAN
    std::string mti, masked_pan, date_time, stan, rrn, terminal_id, merchant_id;
    Money amount;
};

struct MappingResult {
    CanonicalCardTx tx;
    std::vector<std::string> losses;  // what did not survive, and why
};

CardMessage unpack8583(std::string_view wire);
std::string mask_pan(std::string_view pan);
MappingResult map_card_message(const CardMessage& m, int year);
std::string to_cain_like_xml(const CanonicalCardTx& tx);

}  // namespace iso20022
