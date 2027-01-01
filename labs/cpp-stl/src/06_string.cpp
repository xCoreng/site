// 06 string: owning character sequence; slicing copies
#include <charconv>
#include <print>
#include <string>

int main() {
    std::string s = "racecar";
    std::string r(s.rbegin(), s.rend());
    std::println("palindrome {} substr {} find {}", s == r, s.substr(0, 4), s.find("car"));
    std::println("{} {}", std::to_string(42) + "!", std::stoi("123") + 1);

    // from_chars: no allocation, no locale, explicit error code
    const char text[] = "5012x";
    int price = 0;
    auto [ptr, ec] = std::from_chars(text, text + 5, price);
    std::println("price {} consumed {} ok {}", price, ptr - text, ec == std::errc{});
    std::println("absent {}", s.find("zz") == std::string::npos);
}
