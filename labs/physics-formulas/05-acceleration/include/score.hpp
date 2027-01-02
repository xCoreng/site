// Scores detected events against the true ones.
#pragma once
#include "acceleration.hpp"
#include <algorithm>
#include <vector>

namespace score {
struct Result {
    int truth = 0, detected = 0, found = 0, false_alarms = 0;
    double median_delay = 0, p95_delay = 0;   // seconds after the true event began
    double recall() const { return truth ? double(found) / truth : 0; }
    double precision() const { return detected ? double(detected - false_alarms) / detected : 0; }
};

// A detection matches a true event if it starts no earlier than 0.5 s before it
// and no later than `late` seconds after it ends.
inline Result match(const std::vector<acc::Event>& truth, const std::vector<acc::Event>& found, double late) {
    Result r;
    r.truth = static_cast<int>(truth.size());
    r.detected = static_cast<int>(found.size());
    std::vector<char> used(found.size(), 0);
    std::vector<double> delay;
    std::size_t first = 0;
    for (const auto& t : truth) {
        while (first < found.size() && found[first].start < t.start - 0.5) ++first;
        for (std::size_t k = first; k < found.size() && found[k].start <= t.end + late; ++k) {
            if (used[k]) continue;
            used[k] = 1;
            ++r.found;
            delay.push_back(found[k].start - t.start);
            break;
        }
    }
    r.false_alarms = r.detected - static_cast<int>(std::count(used.begin(), used.end(), 1));
    if (!delay.empty()) {
        std::sort(delay.begin(), delay.end());
        r.median_delay = delay[delay.size() / 2];
        r.p95_delay = delay[std::min(delay.size() - 1, delay.size() * 95 / 100)];
    }
    return r;
}
}  // namespace score
