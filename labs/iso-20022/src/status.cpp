// PAYMENT STATUS STATE MACHINE: pacs.002, pacs.004, camt.056, camt.029.
// How to use: book.open(uetr, amount) when you send/receive the pacs.008, then book.apply(e)
// for every later message, in whatever order the network delivers them.
// Where it applies: instant payments, RTGS, correspondent banking, tracker services.
#include "iso20022/status.hpp"

#include <algorithm>
#include <utility>

#include "iso20022/error.hpp"
#include "iso20022/validate.hpp"
#include "iso20022/xml.hpp"

namespace iso20022 {
namespace {
int rank(Status s) {
    switch (s) {
        case Status::RCVD: return 0;
        case Status::ACTC: return 1;
        case Status::ACCP: return 2;
        case Status::PDNG:
        case Status::ACSP: return 3;  // may alternate while in flight
        case Status::ACSC: return 4;  // settled
        case Status::ACCC: return 5;  // creditor account credited
        case Status::RJCT:
        case Status::CANCELLED: return 9;
    }
    return 9;
}
bool settled(Status s) { return s == Status::ACSC || s == Status::ACCC; }
bool dead(Status s) { return s == Status::RJCT || s == Status::CANCELLED; }

std::string fingerprint(const Event& e) {
    return e.uetr + '|' + std::to_string(static_cast<int>(e.kind)) + '|' +
           std::to_string(static_cast<int>(e.status)) + '|' + e.amount.ccy +
           std::to_string(e.amount.minor);
}
}  // namespace

// >>> excerpt:state_machine
Outcome PaymentBook::transition(Payment& p, const Event& e) {
    switch (e.kind) {
        case Kind::StatusReport:
            if (e.status == p.status) return Outcome::Duplicate;
            if (dead(p.status) || (settled(p.status) && dead(e.status)))
                return Outcome::Conflict;  // two final answers: a human must look
            if (!dead(e.status) && rank(e.status) < rank(p.status)) return Outcome::Stale;
            p.status = e.status;
            return Outcome::Applied;
        case Kind::Return:  // money going back: only after settlement
            if (dead(p.status)) return Outcome::Conflict;
            if (!settled(p.status)) return Outcome::Parked;  // it overtook the ACSC
            if (e.amount.ccy != p.amount.ccy || e.amount.minor <= 0 ||
                e.amount.minor > p.amount.minor - p.returned_minor)
                return Outcome::Refused;  // never return more than was paid
            p.returned_minor += e.amount.minor;
            return Outcome::Applied;
        case Kind::CancelRequest:  // a request, NOT a cancellation
            if (dead(p.status)) return Outcome::Refused;
            if (p.recall != Recall::None) return Outcome::Duplicate;
            p.recall = Recall::Requested;
            return Outcome::Applied;
        case Kind::CancelAccepted:
        case Kind::CancelRefused:
            if (p.recall == Recall::None) return Outcome::Parked;  // answer before question
            if (p.recall != Recall::Requested) return Outcome::Conflict;
            p.recall = e.kind == Kind::CancelAccepted ? Recall::Accepted : Recall::Refused;
            // If already settled, the funds only come back with a later pacs.004.
            if (e.kind == Kind::CancelAccepted && !settled(p.status) && !dead(p.status))
                p.status = Status::CANCELLED;  // a rejection already final is not rewritten
            return Outcome::Applied;
    }
    return Outcome::Refused;
}
// <<< excerpt:state_machine

// >>> excerpt:idempotency
Outcome PaymentBook::open(const std::string& uetr, const Money& amount) {
    if (!valid_uetr(uetr) || amount.minor <= 0) return Outcome::Refused;
    const auto [it, inserted] = payments_.try_emplace(uetr, Payment{amount});
    if (!inserted)  // same UETR: a harmless retry only if it says exactly the same thing
        return it->second.amount == amount ? Outcome::Duplicate : Outcome::Conflict;
    replay(uetr, it->second);  // reports that overtook the payment itself
    return Outcome::Applied;
}

Outcome PaymentBook::apply(const Event& e) {
    if (e.sender.empty() || e.msg_id.empty() || !valid_uetr(e.uetr)) return Outcome::Refused;
    const auto [seen, first_time] = seen_.try_emplace({e.sender, e.msg_id}, fingerprint(e));
    if (!first_time)  // redelivery is normal; same id with new content is not
        return seen->second == fingerprint(e) ? Outcome::Duplicate : Outcome::Conflict;

    const auto found = payments_.find(e.uetr);
    const Outcome out = found == payments_.end() ? Outcome::Parked : transition(found->second, e);
    if (out == Outcome::Parked) parked_[e.uetr].push_back(e);
    else if (out == Outcome::Applied) replay(e.uetr, found->second);
    return out;
}

// Progress may unblock parked events: retry until nothing else moves.
void PaymentBook::replay(const std::string& uetr, Payment& p) {
    auto& queue = parked_[uetr];
    for (bool moved = true; moved;) {
        moved = false;
        for (auto it = queue.begin(); it != queue.end(); ++it) {
            const Outcome out = transition(p, *it);
            if (out == Outcome::Parked) continue;
            if (out == Outcome::Conflict || out == Outcome::Refused) exceptions_.push_back(*it);
            queue.erase(it);
            moved = true;
            break;
        }
    }
}
// <<< excerpt:idempotency

const Payment& PaymentBook::at(const std::string& uetr) const {
    const auto it = payments_.find(uetr);
    if (it == payments_.end()) throw Error("UETR_UNKNOWN", uetr);
    return it->second;
}

std::size_t PaymentBook::parked() const {
    std::size_t n = 0;
    for (const auto& [_, q] : parked_) n += q.size();
    return n;
}

Status status_from_code(std::string_view code) {
    static constexpr std::pair<std::string_view, Status> kCodes[] = {
        {"RCVD", Status::RCVD}, {"ACTC", Status::ACTC}, {"ACCP", Status::ACCP},
        {"PDNG", Status::PDNG}, {"ACSP", Status::ACSP}, {"ACSC", Status::ACSC},
        {"ACCC", Status::ACCC}, {"RJCT", Status::RJCT}};
    for (const auto& [c, s] : kCodes)
        if (c == code) return s;
    throw Error("STATUS_UNKNOWN", std::string(code));  // never assume success
}

Event parse_pacs002(std::string_view xml, const std::string& sender) {
    const XmlDoc doc = safe_parse(xml);
    require_root(root_of(doc), "Document", kNsPacs002);
    const xmlNode* body = one(root_of(doc), "FIToFIPmtStsRpt");
    const xmlNode* tx = one(body, "TxInfAndSts");
    Event e;
    e.sender = sender;
    e.msg_id = text_at(body, "GrpHdr/MsgId");
    e.uetr = text_at(tx, "OrgnlUETR");
    e.kind = Kind::StatusReport;
    e.status = status_from_code(text_at(tx, "TxSts"));
    return e;
}

}  // namespace iso20022
