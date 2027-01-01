// 17 string_view: a pointer and a length, no ownership
#include <charconv>
#include <print>
#include <string>
#include <string_view>

// FIX uses SOH (0x01) between tag=value fields
constexpr std::string_view field(std::string_view msg, std::string_view tag) {
    while (!msg.empty()) {
        auto end = msg.find('\x01');
        auto f = msg.substr(0, end);                 // O(1): no copy
        if (f.size() > tag.size() && f.starts_with(tag) && f[tag.size()] == '=')
            return f.substr(tag.size() + 1);
        msg.remove_prefix(end == std::string_view::npos ? msg.size() : end + 1);
    }
    return {};
}

int main() {
    const std::string msg = "35=D\x01" "55=PETR4\x01" "38=500\x01" "44=38.12\x01";
    auto symbol = field(msg, "55");
    int qty = 0;
    auto q = field(msg, "38");
    std::from_chars(q.data(), q.data() + q.size(), qty);
    std::println("symbol {} qty {} inside buffer {}", symbol, qty,
                 symbol.data() >= msg.data() && symbol.data() < msg.data() + msg.size());
    std::println("sizeof(string_view) {}", sizeof(std::string_view));
}
