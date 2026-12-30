#pragma once
#include <stdexcept>
#include <string>

namespace iso20022 {

// Every failure path throws. There is no "best effort" result: fail closed.
struct Error : std::runtime_error {
    Error(std::string code_, const std::string& detail)
        : std::runtime_error(code_ + ": " + detail), code(std::move(code_)) {}
    std::string code;
};

}  // namespace iso20022
