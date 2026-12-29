#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

// Ranking policy common to the isolated Mac observer and the offline test.
// The caller provides a sorted ordinary shortlist. This layer has no world
// access, no RNG, no command submission and no second scheduling pass.
namespace sihai::survey_choice {
using Id = std::uint32_t;
constexpr Id invalid = UINT32_MAX;
constexpr std::size_t limit = 256;

enum Terrain : unsigned { local = 1, gap = 2, outlet = 4 };
enum Context : unsigned { cautious = 1, outward = 2, setback = 4 };

struct Option {
    Id system{};
    std::int32_t score{};
    unsigned terrain{};
    bool nominated{};
};

// Preserve travel cost and the game's preference for known settlement
// opportunities. The route already pays for distance in the native score.
// A missing observation leaves that score alone. No uncharted deposits.
constexpr unsigned bonus(unsigned terrain, unsigned persona) noexcept {
    if (!(terrain & local)) return 0;
    unsigned extra = 1;
    if (terrain & gap) extra += 1 + ((persona & (cautious | setback)) ? 2 : 0);
    if ((terrain & outlet) && (persona & outward) && !(persona & setback)) extra += 2;
    return extra > 4 ? 4 : extra;
}

constexpr std::int64_t utility(const Option& option, unsigned persona) noexcept {
    // Use 64-bit arithmetic even for the largest positive engine score.
    return std::int64_t(option.score) * (8 + bonus(option.terrain,persona));
}

struct Decision {
    std::size_t neutral{}, leader{}, proposal{limit}, observed{};
    const char* reason{"invalid_span"};
    bool valid{};
    bool may_select() const noexcept { return valid && reason == nullptr; }
};

inline Decision compare(const Option* rows,std::size_t n,unsigned persona) noexcept {
    Decision d;
    if (!n || n > limit || !rows || persona > 7) return d;
    std::array<Id,limit> systems;
    for (std::size_t i=0; i<n; ++i) {
        const auto& row=rows[i];
        if (row.system==invalid || (i && row.score > rows[i-1].score) ||
            (row.terrain && (!(row.terrain & local) || row.terrain>7))) {
            d.reason="sequence";
            return d;
        }
        systems[i]=row.system;
        if (row.nominated) {
            if (d.proposal != limit) {
                d.reason="ambiguous";
                return d;
            }
            d.proposal=i;
        }
        d.observed += row.terrain != 0;
        if (row.score <= 0) continue;
        // Strictly greater keeps the original tie-breaker. The two
        // comparisons use the same rows, scores and original ordering.
        if (utility(row,0) > utility(rows[d.neutral],0)) d.neutral=i;
        if (utility(row,persona) > utility(rows[d.leader],persona)) d.leader=i;
    }
    // Do not log or consume a permit for a shortlist whose identities
    // are not unique. Work only on the copy, never sort the live rows.
    std::sort(systems.begin(),systems.begin()+n);
    if (std::adjacent_find(systems.begin(),systems.begin()+n)!=systems.begin()+n) {
        d.reason="ambiguous";
        return d;
    }
    d.valid=true;
    if (d.proposal==limit) d.reason="absent";
    else if (!d.proposal) d.reason="agreed";
    else if (!(rows[d.proposal].terrain & local)) d.reason="missing_map";
    else if (rows[d.proposal].score<=0) d.reason="too_far";
    else if (!d.leader) d.reason="local_tie";
    else if (d.leader!=d.proposal) d.reason="other_local";
    else d.reason=nullptr;
    return d;
}

// Apply to a caller-owned array only after the original list was validated,
// an exact live nomination won and the independent one-shot permit was spent.
// Preserve the complete row and all other relative ranks.
template<std::size_t Width>
inline void promote(std::byte* rows, std::size_t index) noexcept {
    std::array<std::byte,Width> copy;
    std::memcpy(copy.data(),rows+index*Width,Width);
    std::memmove(rows+Width,rows,index*Width);
    std::memcpy(rows,copy.data(),Width);
}
} // namespace sihai::survey_choice
