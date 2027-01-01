// 09 stack, queue, deque: LIFO, FIFO, both ends
#include <algorithm>
#include <deque>
#include <print>
#include <queue>
#include <stack>

struct Lot { int qty; int price; };

int main() {
    std::stack<int> st; st.push(1); st.push(2);
    std::queue<int> q; q.push(1); q.push(2);
    std::deque<int> d = {2, 3};
    d.push_front(1); d.push_back(4);
    std::println("stack {} queue {} deque {}{}", st.top(), q.front(), d.front(), d.back());

    // FIFO lot matching: sell 150 against lots bought in order
    std::queue<Lot> lots;
    lots.push({100, 10});
    lots.push({100, 12});
    int to_sell = 150, sale_price = 15, pnl = 0;
    while (to_sell > 0 && !lots.empty()) {
        Lot& l = lots.front();
        int used = std::min(l.qty, to_sell);
        pnl += used * (sale_price - l.price);
        l.qty -= used;
        to_sell -= used;
        if (l.qty == 0) lots.pop();
    }
    std::println("realised {} open qty {}", pnl, lots.front().qty);
}
