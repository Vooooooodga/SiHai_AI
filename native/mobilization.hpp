#pragma once

// Campaign policy only. No game objects, ABI, identity or resource arithmetic.
#include <array>
#include <cstdint>
#include <string_view>

namespace sihai::navy::mobilization {
using Bits = std::uint32_t;

// Diagnostic join key, unique only inside one day's probes. Never turn a
// malformed or duplicated token into a valid observation by taking the last.
struct Sample {
    static constexpr std::string_view prefix{"sh169_slot"};
    Bits index{};
    bool invalid{};
    constexpr void see(std::string_view name) noexcept {
        if (!name.starts_with(prefix)) return;
        name.remove_prefix(prefix.size());
        if (index || name.size() != 2 || name[0] < '0' || name[0] > '9' ||
            name[1] < '0' || name[1] > '9') {
            invalid = true;
            return;
        }
        index = 10U * Bits(name[0] - '0') + Bits(name[1] - '0');
        if (!index || index > 64) invalid = true;
    }
    [[nodiscard]] constexpr Bits slot() const noexcept { return invalid ? 0 : index; }
};

// One decision, not three accumulating bonuses. The one-day copy is
// written by the script only when the current budget can actually be used.
enum class Purpose : Bits { none = 0, response = 1, hidden = 2, frontier = 4 };
struct Pair {
    Purpose purpose;
    std::string_view live, ticket;
};
inline constexpr std::array purposes{
    Pair{Purpose::response, "sh166_response", "sh169_response"},
    Pair{Purpose::hidden, "sh166_hidden", "sh169_hidden"},
    Pair{Purpose::frontier, "sh166_expansion", "sh169_frontier"}
};
inline constexpr std::array<std::string_view, 7> conflicts{
    "sh166_save", "sh_refit28_build", "sh_refit28_upgrade", "sh_refit28_due",
    "sh_refit28_watch", "sh_refit28_loss", "sh_mask121_response"
};

struct Decision {
    Bits live{}, ticket{};
    constexpr void see(std::string_view name) noexcept {
        for (const auto& pair : purposes) {
            if (name == pair.live) live |= static_cast<Bits>(pair.purpose);
            if (name == pair.ticket) ticket |= static_cast<Bits>(pair.purpose);
        }
    }
    [[nodiscard]] constexpr Purpose confirmed() const noexcept {
        if (live == ticket)
            for (const auto& pair : purposes)
                if (live == static_cast<Bits>(pair.purpose)) return pair.purpose;
        return Purpose::none;
    }
};

constexpr bool conflicting(std::string_view name) noexcept {
    for (const auto flag : conflicts)
        if (name == flag) return true;
    return false;
}
} // namespace sihai::navy::mobilization
