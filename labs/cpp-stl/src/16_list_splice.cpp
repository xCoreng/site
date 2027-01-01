// 16 list and splice: an LRU cache with O(1) operations on average
#include <cstddef>
#include <list>
#include <print>
#include <string>
#include <unordered_map>
#include <utility>

class Lru {
    using Item = std::pair<int, std::string>;
    std::list<Item> order_;  // front = most recently used
    std::unordered_map<int, std::list<Item>::iterator> index_;
    std::size_t capacity_;
public:
    explicit Lru(std::size_t c) : capacity_(c) {}
    const std::string* get(int key) {
        auto it = index_.find(key);
        if (it == index_.end()) return nullptr;
        order_.splice(order_.begin(), order_, it->second);  // relink, no copy
        return &it->second->second;
    }
    void put(int key, std::string value) {
        if (capacity_ == 0) return;
        if (get(key)) { order_.front().second = std::move(value); return; }
        if (order_.size() == capacity_) {
            index_.erase(order_.back().first);
            order_.pop_back();
        }
        order_.emplace_front(key, std::move(value));
        index_[key] = order_.begin();
    }
};

int main() {
    Lru cache(2);
    cache.put(1, "PETR4");
    cache.put(2, "VALE3");
    cache.get(1);
    cache.put(3, "ITUB4");  // evicts key 2
    std::println("1:{} 2:{} 3:{}", *cache.get(1), cache.get(2) ? "hit" : "miss", *cache.get(3));
}
