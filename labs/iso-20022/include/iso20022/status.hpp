#pragma once
#include <map>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "iso20022/money.hpp"

namespace iso20022 {

inline constexpr std::string_view kNsPacs002 = "urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10";

enum class Status { RCVD, ACTC, ACCP, PDNG, ACSP, ACSC, ACCC, RJCT, CANCELLED };
enum class Recall { None, Requested, Accepted, Refused };
enum class Outcome { Applied, Duplicate, Stale, Parked, Conflict, Refused };

enum class Kind { StatusReport /*pacs.002*/, Return /*pacs.004*/,
                  CancelRequest /*camt.056*/, CancelAccepted /*camt.029 CNCL*/,
                  CancelRefused /*camt.029 RJCR*/ };

struct Event {
    std::string sender;  // BIC of the sender
    std::string msg_id;  // unique per sender
    std::string uetr;
    Kind kind{};
    Status status{};     // StatusReport only
    Money amount{};      // Return only
};

struct Payment {
    Money amount;
    Status status = Status::RCVD;
    Recall recall = Recall::None;
    std::int64_t returned_minor = 0;
};

class PaymentBook {
public:
    Outcome open(const std::string& uetr, const Money& amount);  // the pacs.008 itself
    Outcome apply(const Event& e);
    const Payment& at(const std::string& uetr) const;
    std::size_t parked() const;
    // Parked events that, once replayed, were refused or contradictory: work for a human.
    const std::vector<Event>& exceptions() const { return exceptions_; }

private:
    Outcome transition(Payment& p, const Event& e);
    void replay(const std::string& uetr, Payment& p);
    std::map<std::string, Payment> payments_;
    std::map<std::pair<std::string, std::string>, std::string> seen_;  // (sender, msg_id)
    std::map<std::string, std::vector<Event>> parked_;       // by UETR
    std::vector<Event> exceptions_;
};

Status status_from_code(std::string_view code);
Event parse_pacs002(std::string_view xml, const std::string& sender);

}  // namespace iso20022
