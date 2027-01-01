// 04 priority_queue: binary heap, O(log n) push and pop, O(1) top
#include <functional>
#include <print>
#include <queue>
#include <vector>

struct Event {
    long time_ns;
    int seq;
    bool operator>(const Event& o) const {
        return time_ns != o.time_ns ? time_ns > o.time_ns : seq > o.seq;
    }
};

int main() {
    std::priority_queue<int> pq;
    for (int x : {3, 8, 1}) pq.push(x);
    std::priority_queue<int, std::vector<int>, std::greater<int>> mn;
    for (int x : {3, 8, 1}) mn.push(x);
    std::println("max top {} min top {}", pq.top(), mn.top());

    // Discrete-event simulator: earliest time first, then arrival sequence
    std::priority_queue<Event, std::vector<Event>, std::greater<>> q;
    q.push({200, 1});
    q.push({100, 2});
    q.push({100, 3});
    while (!q.empty()) {
        std::print("({},{}) ", q.top().time_ns, q.top().seq);
        q.pop();
    }
    std::println("");
}
