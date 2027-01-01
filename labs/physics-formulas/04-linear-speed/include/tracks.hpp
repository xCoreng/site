// Reader of the Danish Maritime Authority daily CSV and the cleaning rules of this lab.
#pragma once
#include "window.hpp"
#include <boost/iostreams/device/mapped_file.hpp>
#include <charconv>
#include <limits>
#include <map>
#include <string>
#include <string_view>

namespace ls {
struct Counts {
    long rows = 0, class_a = 0, bad_position = 0, bad_time = 0, same_second = 0, conflicting = 0,
         jumps = 0, kept = 0,
         vessels = 0, breaks = 0;
};
struct Track { std::vector<Fix> fixes; double length_m = 0; std::string type; };
using Fleet = std::map<long, Track>;

inline std::string_view field(std::string_view line, int index) {
    std::size_t from = 0;
    for (int i = 0; i < index; ++i) {
        from = line.find(',', from);
        if (from == std::string_view::npos) return {};
        ++from;
    }
    return line.substr(from, line.find(',', from) - from);
}
inline double number(std::string_view s) {
    double v = std::numeric_limits<double>::quiet_NaN();
    std::from_chars(s.data(), s.data() + s.size(), v);
    return v;
}
// "dd/mm/yyyy hh:mm:ss" to seconds from midnight; the file holds one day.
inline std::optional<double> seconds_of_day(std::string_view s) {
    if (s.size() != 19 || s[10] != ' ' || s[13] != ':' || s[16] != ':') return std::nullopt;
    const double h = number(s.substr(11, 2)), m = number(s.substr(14, 2)), sec = number(s.substr(17, 2));
    if (!(h >= 0 && h < 24 && m >= 0 && m < 60 && sec >= 0 && sec < 60)) return std::nullopt;
    return h * 3600 + m * 60 + sec;
}

// Sorts by time, keeps one fix per second and drops impossible jumps.
// `breaks` receives the indices where the anchor was replaced: the fixes on the two sides are not one motion
// (typically two transmitters sharing one identifier), so no window may span them.
inline std::vector<Fix> clean(std::vector<Fix> in, Counts& c, std::vector<std::size_t>* breaks = nullptr) {
    std::stable_sort(in.begin(), in.end(), [](const Fix& a, const Fix& b) { return a.t < b.t; });
    std::vector<Fix> out;
    out.reserve(in.size());
    int rejected_in_a_row = 0;
    for (const auto& f : in) {
        if (!out.empty() && f.t == out.back().t) {   // the same second heard by several stations
            ++c.same_second;
            if (f.lat != out.back().lat || f.lon != out.back().lon) ++c.conflicting;
            continue;
        }
        if (!out.empty() && (distance(out.back(), f) / Seconds{f.t - out.back().t}).knots() > max_plausible_knots) {
            ++c.jumps;
            if (++rejected_in_a_row < 5) continue;   // five in a row: the anchor was the wrong one
            if (breaks) breaks->push_back(out.size());
        }
        rejected_in_a_row = 0;
        out.push_back(f);
    }
    c.kept += static_cast<long>(out.size());
    return out;
}
inline void add_row(std::string_view line, Fleet& fleet, Counts& c) {
    ++c.rows;
    if (field(line, 1) != "Class A") return;
    ++c.class_a;
    const auto t = seconds_of_day(field(line, 0));
    if (!t) { ++c.bad_time; return; }
    const double lat = number(field(line, 3)), lon = number(field(line, 4));
    if (!valid_position(lat, lon)) { ++c.bad_position; return; }
    const long mmsi = static_cast<long>(number(field(line, 2)));
    double sog = number(field(line, 7));
    if (!(sog >= 0 && sog < 102.2)) sog = std::numeric_limits<double>::quiet_NaN();  // 102.3 = not available
    auto& tr = fleet[mmsi];
    tr.fixes.push_back({*t, lon, lat, static_cast<float>(sog), static_cast<float>(number(field(line, 8)))});
    if (tr.type.empty()) {
        const auto type = field(line, 13);
        if (!type.empty() && type != "Undefined") tr.type = std::string(type);
    }
    if (const double len = number(field(line, 16)); len > 0) tr.length_m = len;
}
inline Fleet read_day(const std::string& path, Counts& c) {
    const boost::iostreams::mapped_file_source file(path);
    std::string_view all(file.data(), file.size());
    Fleet fleet;
    std::size_t from = all.find('\n') + 1;   // header
    while (from < all.size()) {
        std::size_t to = all.find('\n', from);
        if (to == std::string_view::npos) to = all.size();
        add_row(all.substr(from, to - from), fleet, c);
        from = to + 1;
    }
    c.vessels = static_cast<long>(fleet.size());
    Fleet tracks;   // one entry per continuous track: a vessel has more than one after a break
    for (auto& [mmsi, tr] : fleet) {
        std::vector<std::size_t> breaks;
        const auto kept = clean(std::move(tr.fixes), c, &breaks);
        breaks.push_back(kept.size());
        c.breaks += static_cast<long>(breaks.size()) - 1;
        std::size_t from = 0;
        for (std::size_t part = 0; part < breaks.size(); ++part) {
            const long key = mmsi + (static_cast<long>(part) << 32);
            tracks[key] = {{kept.begin() + static_cast<std::ptrdiff_t>(from),
                            kept.begin() + static_cast<std::ptrdiff_t>(breaks[part])}, tr.length_m, tr.type};
            from = breaks[part];
        }
    }
    return tracks;
}
}  // namespace ls
