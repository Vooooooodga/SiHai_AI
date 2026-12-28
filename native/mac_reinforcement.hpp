#pragma once
#include "replacement.hpp"

// Private Mac experiment. Never part of the script Mod or its installer.
namespace sihai::navy::mac {
struct CountryAI;
struct Fleet;
struct Reinforcement;

// Zero is a real country/resource index in the game. Preserve the full
// generation bits and use the same mapping for both quote and payment.
constexpr Id key(std::uint32_t ref) noexcept {
    return ref == UINT32_MAX ? 0 : Id{ref} + 1;
}

// Borrowed for one synchronous, exclusive evaluation in the simulation.
// The producer must bind this exact offer to its design, yard and price
// while the game's single-entry reinforcement plan is still alive.
// Pointers must never be saved across ticks or supplied from outside the game.
struct Evaluation {
    const Review& review;
    CountryAI& actor;
    const Fleet& fleet;
    const Reinforcement& line;
    std::uint32_t lines{};
    bool exclusiveGameTick{}, verifiedSingleOffer{};
    int trialDirectory{-1}; // private, opened once per isolated trial, not a save
};

enum class Step {
    untouched, context, build, actor, fleet, queue, reviewed, payload,
    eligibility, quoteMismatch, permission, refused, unconfirmed, pending
};

// Keep this instance for the downstream receipts. No registration,
// autonomous startup or game call during library initialization.
class Trial final {
    Replacement replacement_;
    Step step_{};
public:
    explicit Trial(Mandate m) noexcept : replacement_(m) {}
    [[nodiscard]] Result submit(const Evaluation&) noexcept;
    [[nodiscard]] Step step() const noexcept { return step_; }
    [[nodiscard]] Stage observe(const Receipt& r) noexcept {
        return replacement_.receiptStage(r);
    }
};
} // namespace sihai::navy::mac
