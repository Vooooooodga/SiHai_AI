#pragma once

// Campaign policy only. No game objects, ABI, identity or resource arithmetic.
#include <array>
#include <cstdint>
#include <string_view>

namespace sihai::navy::mobilization {
using Bits = std::uint32_t;

// A preparation ID, not an authorization or a persistent game identity.
// Do not accept partial numbers, duplicate flags or a different encoding
// in the one-shot configuration and the script.
struct Run {
    static constexpr std::string_view prefix{"shrun_"};
    static constexpr unsigned digits = 16;
    std::uint64_t number{};
    bool invalid{};
    [[nodiscard]] static constexpr std::uint64_t parse(std::string_view text) noexcept {
        if (text.size() != digits || text.front() == '0') return 0;
        std::uint64_t result{};
        for (char digit : text) {
            if (digit < '0' || digit > '9') return 0;
            result = result * 10 + static_cast<unsigned>(digit - '0');
        }
        return result;
    }
    constexpr void see(std::string_view name, std::string_view tag = prefix) noexcept {
        if (!name.starts_with(tag)) return;
        if (number || invalid) {
            invalid = true;
            return;
        }
        number = parse(name.substr(tag.size()));
        invalid = !number;
    }
    [[nodiscard]] constexpr std::uint64_t id() const noexcept { return invalid ? 0 : number; }
};
static_assert(Run::prefix.size() + Run::digits <= 22);

// Diagnostic join key, unique only inside one day's probes. Never turn a
// malformed or duplicated token into a valid observation by taking the last.
struct Sample {
    static constexpr std::string_view prefix{"sh169_slot"};
    Bits index{};
    bool invalid{};
    constexpr void see(std::string_view name, std::string_view tag = prefix) noexcept {
        if (!name.starts_with(tag)) return;
        name.remove_prefix(tag.size());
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
enum class Purpose : Bits { none = 0, response = 1, hidden = 2, frontier = 4, routine = 8 };
struct Pair {
    Purpose purpose;
    std::string_view live, ticket;
};
inline constexpr std::array purposes{
    Pair{Purpose::response, "sh166_response", "sh169_response"},
    Pair{Purpose::hidden, "sh166_hidden", "sh169_hidden"},
    Pair{Purpose::frontier, "sh166_expansion", "sh169_frontier"},
    Pair{Purpose::routine, "sh214_review", "sh214_ticket"}
};
// A mixed navy needs two budgets, but is a single spending decision.
// The 150-day release and the one-day order must specify the same route.
enum class ShipInput : Bits {
    none = 0, alloy = 1, mineral = 2, food = 4, mixed = 8, invalid = 15
};
struct MaterialRule {
    ShipInput input;
    std::string_view release, approval, review;
};
inline constexpr std::array materials{
    MaterialRule{ShipInput::alloy,   "sh203_alloy",   "sh212_alloy",   "sh214_mat_alloy"},
    MaterialRule{ShipInput::mineral, "sh203_mineral", "sh212_mineral", "sh214_mat_mineral"},
    MaterialRule{ShipInput::food,    "sh203_food",    "sh212_food",    "sh214_mat_food"},
    MaterialRule{ShipInput::mixed,   "sh203_mixed",   "sh212_mixed",   "sh214_mat_mixed"}
};
static_assert([] {
    Bits used{};
    for (const auto& rule : materials) {
        const auto bit = static_cast<Bits>(rule.input);
        if (!bit || (bit & (bit - 1)) || (used & bit) ||
            rule.release.size() > 22 || rule.approval.size() > 22 ||
            !rule.release.starts_with("sh203_") || !rule.approval.starts_with("sh212_") ||
            rule.review.size() > 22 || !rule.review.starts_with("sh214_mat_") ||
            rule.review.substr(10) != rule.approval.substr(6) ||
            rule.release.substr(6) != rule.approval.substr(6)) return false;
        used |= bit;
    }
    return used == static_cast<Bits>(ShipInput::invalid);
}());

// The exact-design submission still requires an independently priced
// conventional alloy hull. Only the game's own planner selects other hulls.
enum class OrderPath { quotedAlloy, domesticPlanner };

inline constexpr std::array<std::string_view, 6> conflicts{
    "sh166_save", "sh_refit28_build", "sh_refit28_upgrade", "sh_refit28_due",
    "sh_refit28_loss", "sh_mask121_response"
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

// A one-day script approval may outlive its basis. These values are also
// recorded in observation-only mode. They never create an approval.
enum class Veto : Bits {
    none = 0, campaign = 1, pause = 2, priority = 3, alert = 4,
    exposed = 5, frontier = 6, reason = 7, peer = 8, peerTicket = 9, material = 10,
    handoff = 11
};

constexpr const char* changed(Veto veto) noexcept {
    switch (veto) {
        case Veto::campaign: return "recheck_campaign";
        case Veto::pause: return "recheck_pause";
        case Veto::priority: return "recheck_priority";
        case Veto::alert: return "recheck_alert";
        case Veto::exposed: return "recheck_exposed";
        case Veto::frontier: return "recheck_frontier";
        case Veto::peer: return "recheck_peer";
        case Veto::peerTicket: return "recheck_ticket";
        case Veto::material: return "recheck_material";
        case Veto::handoff: return "recheck_handoff";
        default: return "recheck_reason";
    }
}

// Additional unconditional country-flag exclusions in sh190_safety and
// both sh166_room paths for a managed, non-nomadic empire.
// The refit checks already belong to conflicts. Dynamic conditions such
// as yard ownership, peer identity and affordability stay in the script.
inline constexpr std::string_view priorityFlags[]{
    "sh_reset", "sh_debate", "sh_w30_ship", "sh_w30_hold", "sh_w30_committed", "sh_arm43_ready",
    "sh_trend_ports", "sh_trend_patrol", "sh_dispatch28_fund", "sh_mask80_orders",
    "sh_mask99_standby", "sh_mask45_surge", "sh_mask45_buffer", "sh_stage48_recover",
    "sh_stage48_defend", "sh_after_war", "sh_joint_reserve", "sh_supply_call",
    "sh_hazard", "sh_front41_build", "sh_war39_rebuild", "sh_posture42_hold",
    // sh_special_danger. sh_hit_crisis also fails sh_peace39_clear.
    "sh_alarm", "sh_hit_crisis", "sh_hit_raid", "sh_fire_crisis", "sh_fire_raid",
    "sh_home_breached", "sh_ground_alert", "sh_mode30_rebuild"
};
static_assert([] {
    for (auto flag : priorityFlags)
        if (flag.size() > 22 || !flag.starts_with("sh_")) return false;
    return true;
}());

struct Context {
    bool start{}, campaign{}, retired{}, paused{}, priority{};
    bool alert{}, watching{}, cast{}, exposed{}, edge{};
    bool selectedAI{}, selectedPlayer{}, secondWindow{};
    bool modeValid{}, planLive{}, midpoint{}, committed{};
    bool fleetAccepts{}, familyKnown{};
    // Snapshot issued with the defence decision, before the first native
    // observation. 0 is absent. 7 is malformed or ambiguous and stays so.
    Bits peerTicket{};
    ShipInput material{}, approvedMaterial{};
    bool reviewMaterial{};

    constexpr void seeMaterial(std::string_view name, bool approval, bool review = false) noexcept {
        auto& destination = approval ? approvedMaterial : material;
        if (destination == ShipInput::none) {
            for (const auto& rule : materials) {
                if (name == (approval ? rule.approval : review ? rule.review : rule.release)) {
                    destination = rule.input;
                    if (!approval) reviewMaterial = review;
                    return;
                }
            }
        }
        // Unknown or duplicate entries cannot be repaired by a later flag.
        destination = ShipInput::invalid;
    }

    [[nodiscard]] constexpr bool accepts(OrderPath path) const noexcept {
        if (material != approvedMaterial) return false;
        if (path == OrderPath::quotedAlloy) return !reviewMaterial && material == ShipInput::alloy;
        if (path == OrderPath::domesticPlanner)
            for (const auto& rule : materials)
                if (rule.input == material) return true;
        return false;
    }

    // The script binds a single A/B selection to its controller. These
    // local witnesses cannot identify a foreign empire or read its data.
    // Zero means absent or ambiguous. Only a defensive bid needs them.
    [[nodiscard]] constexpr Bits selection() const noexcept {
        if (selectedAI == selectedPlayer) return 0;
        return (selectedAI ? 1U : 2U) | (secondWindow ? 4U : 0U);
    }

    constexpr void see(std::string_view name) noexcept {
        if (name.starts_with("sh169_peer")) {
            if (peerTicket) peerTicket = 7;
            else if (name == "sh169_peer1") peerTicket = 1;
            else if (name == "sh169_peer2") peerTicket = 2;
            else if (name == "sh169_peer5") peerTicket = 5;
            else if (name == "sh169_peer6") peerTicket = 6;
            else peerTicket = 7;
        }
        else if (name.starts_with("sh203_")) seeMaterial(name, false);
        else if (name.starts_with("sh214_mat_")) seeMaterial(name, false, true);
        else if (name.starts_with("sh212_")) seeMaterial(name, true);
        else if (name == "sh_start") start = true;
        else if (name == "sh_campaign_028") campaign = true;
        else if (name == "sh_retired" || name == "sihai_l3_initial_ai" ||
                 name == "sihai_l4_initial") retired = true;
        else if (name == "sh190_wait" || name == "sh166_rest") paused = true;
        else if (name == "sh_mode30_valid") modeValid = true;
        else if (name == "sh_plan_live") planLive = true;
        else if (name == "sh_plan_midpoint") midpoint = true;
        else if (name == "sh_task290_active" || name == "sh_n71_committed") committed = true;
        else if (name == "sh156_accept") fleetAccepts = true;
        else if (name == "sh_refit64_typed") familyKnown = true;
        else if (name == "sh166_alert") alert = true;
        else if (name == "sh166_watch") watching = true;
        else if (name == "sh192_selected_ai") selectedAI = true;
        else if (name == "sh192_selected_player") selectedPlayer = true;
        else if (name == "sh166_b") secondWindow = true;
        else if (name == "sh_mask80_cast") cast = true;
        else if (name == "sh_mask80_exposed") exposed = true;
        else if (name == "sh_aim31_edge") edge = true;
        else if (name == "declared_crisis") priority = true;
        else if (!priority && name.starts_with("sh_")) {
            for (auto flag : priorityFlags) {
                if (name == flag) {
                    priority = true;
                    break;
                }
            }
        }
    }

    [[nodiscard]] constexpr Veto veto(Purpose purpose, OrderPath path) const noexcept {
        if (!start || !campaign || retired) return Veto::campaign;
        if (paused) return Veto::pause;
        // sh_mode30_civil and sh166_edge_gap both exclude sh_task290_live.
        // A single lingering project flag cannot establish that conjunction.
        // The actual sh_mode30 variable remains a script-side check.
        if (priority || !modeValid || (committed && planLive && midpoint)) return Veto::priority;
        if (!accepts(path) || reviewMaterial != (purpose == Purpose::routine)) return Veto::material;
        // The first national launch can clear the watch before the
        // original fleet receives a same-family replacement (event 283).
        if (fleetAccepts && familyKnown) return Veto::handoff;
        if (purpose != Purpose::response && peerTicket) return Veto::peerTicket;
        switch (purpose) {
            case Purpose::response:
                if (!alert || watching) return Veto::alert;
                if (!selection()) return Veto::peer;
                return selection() == peerTicket ? Veto::none : Veto::peerTicket;
            case Purpose::hidden: return cast && !exposed ? Veto::none : Veto::exposed;
            case Purpose::frontier: return edge && (!cast || exposed) ? Veto::none : Veto::frontier;
            case Purpose::routine:
                return path == OrderPath::domesticPlanner ? Veto::none : Veto::reason;
            default: return Veto::reason;
        }
    }
};
} // namespace sihai::navy::mobilization
