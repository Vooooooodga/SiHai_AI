#pragma once

// SiHai-owned C++ types, NOT the ABI or object layout of the game.
// One order per postwar decision, synchronous use on the simulation thread.
#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <string_view>

namespace sihai::navy {
using Id = std::uint64_t; // generation aware; the adapter must map invalid ids to zero
inline constexpr std::size_t maxItems = 256; // decline oversized or incomplete snapshots

struct Mandate {
    Id session{}, country{}, fleet{}, formation{}, loss{}, design{};
    std::uint32_t issued{};  // absolute game day, never wall time
    bool operator==(const Mandate&) const = default;
};

struct Line {
    Id design{};
    std::uint32_t wanted{}, present{}, building{}, inbound{};
    std::string_view shipSize{}; // native design's ship size key
};

struct Cost {
    Id resource{};
    std::int64_t available{}, reserved{}, price{};  // same native fixed-point units
};

struct Charge {
    Id resource{};
    std::int64_t amount{}; // positive, in the same units as Cost::price
    bool operator==(const Charge&) const = default;
};

// RC26. These are the names used by the *generated* collection. A reader
// must evaluate country triggers with that country as ROOT. For sh156_home,
// count all qualifying fleets and return the id only for a unique match.
enum class Fact : std::uint8_t { unknown, no, yes };
inline constexpr std::array<std::string_view, 3> countryTriggers{
    "sh_028_active", "sh135_build_alloys", "sh135_build_food"
};
inline constexpr std::string_view homeTrigger = "sh156_home";
inline constexpr std::array<std::string_view, 5> requireFlags{
    "sh_refit28_lock", "sh_refit28_build", "sh_refit28_watch",
    "sh_refit64_typed", "sh156_accept"
};
inline constexpr std::array<std::string_view, 5> excludeFlags{
    "sh_refit28_due", "sh_refit28_upgrade", "sh_refit141_pair",
    "sh_refit28_launch", "sh156_pending"
};
inline constexpr std::string_view lossPrefix = "sh_refit64_lost_";
inline constexpr std::array<std::string_view, 18> families{
    "corvette", "frigate", "destroyer", "cruiser", "battleship", "titan",
    "bio_titan", "mauler", "weaver", "harbinger", "stinger",
    "cosmo_crisis_destroyer", "cosmo_crisis_battlecruiser", "cosmo_crisis_titan",
    "cosmo_crisis_mauler", "cosmo_crisis_weaver", "cosmo_crisis_harbinger",
    "cosmo_crisis_stinger"
};
struct Policy {
    std::array<Fact, countryTriggers.size()> triggers{};
    std::array<Fact, requireFlags.size()> required{};
    std::array<Fact, excludeFlags.size()> excluded{};
    std::array<Fact, families.size()> lost{}; // country flag lossPrefix + family
    Id uniqueHome{};
};

// Exact paid item offered for *this* vacancy by the fleet planner.
// Ordinary ships, even of the same design, have no return-to-template proof.
enum class Item { unknown, ordinaryShip, reinforcement, federation, community };
struct Plan {
    Item item{};
    Id country{}, formation{}, design{}, yard{}, constructionQueue{};
    std::uint32_t quantity{};
    bool operator==(const Plan&) const = default;
};

// A view must be from the current tick and cease to be used before submitting.
// Unconfirmed values cannot authorize an order. Do not reconstruct missing
// queues, prices, permissions or country ids from a log, a name or a save.
struct Review {
    Mandate current{};
    std::uint32_t day{};
    Id owner{}, controller{}, payer{}, templateFleet{};
    bool singlePlayer{}, nonIronman{}, computerControlled{}, ordinaryIndependent{};
    bool peacetime{}, noEmergency{};
    Policy policy{};
    Plan plan{};
    bool ordinaryMilitaryFleet{}, underCommandLimit{}, navalRoom{};
    bool yardAvailable{}, engineAllows{}, completeRoster{}, completeCosts{};
    bool previousAttemptExcluded{};  // including a load within this mandate
    std::span<const Line> ships{};
    std::span<const Cost> costs{};
};

enum class Result {
    noMandate, oldMandate, wrongActor, interrupted, unsuitable, insufficientEvidence,
    noVacancy, ambiguous, inProgress, noFunds, unavailable, ready,
    duplicate, wrongContext, declined, aiPending, unknown
};

[[nodiscard]] Result assess(const Mandate&, const Review&) noexcept;

// Only confirmed retention by the AI command queue counts as pending.
// A call return or a debug print before construction insertion is insufficient.
enum class Send { unknown, declined, aiPending };
struct Submission {
    Send state{};
    Id request{}; // host correlation for retained command, never an address
};
struct Host {
    virtual bool ownerThread() const noexcept = 0;
    virtual Review read(const Mandate&) noexcept = 0;
    // Recheck eligibility, AI budget, reservation and target. Decline any
    // change to the approved positive charges. Never retain the span.
    // Consume the grant durably before handing off. No bulk/player dispatch.
    virtual Submission submitOnce(const Mandate&, std::uint32_t day, const Plan&,
                                  std::span<const Charge> approved) noexcept = 0;
protected:
    ~Host() = default;
};

// Held by value for one decision. No heap, timers, globals or cached engine pointers.
struct Receipt;
enum class Stage;
class Replacement final {
    Mandate mandate_;
    bool spent_{};
    Id request_{};
    Plan plan_{};
    std::array<Charge, maxItems> approved_{};
    std::size_t count_{};
    std::uint32_t submittedDay_{}, queuedDay_{}, paidDay_{}, completedDay_{};
    std::optional<std::uint32_t> observedDay_{}, rosterDay_{};
    Id sequence_{}, command_{}, order_{}, posting_{}, ship_{};
public:
    explicit Replacement(Mandate key) noexcept : mandate_(key) {}
    Replacement(const Replacement&) = delete;
    Replacement& operator=(const Replacement&) = delete;
    [[nodiscard]] Result tryOnce(Host&) noexcept;
    [[nodiscard]] Stage receiptStage(const Receipt&) noexcept;
};

// Only needed when establishing the first queue receipt. The host has to
// follow the retained request to its own dispatch record. The dispatch and
// execution keys must come from both sides of the handoff independently.
// Leave the keys zero if the only evidence is time, address, payer or design.
// before/after bracket this insertion, not two different simulation ticks.
struct QueueChange {
    Id request{}, dispatchedCommand{}, queue{}, returnedOrder{};
    std::span<const Id> before{}, after{};
    bool complete{};
    std::optional<std::uint32_t> day{}; // actual insertion, not the next poll
};

// Read from one committed debit posting, independently tied to the execution.
// Never copy the quote or infer a debit from balance changes. Complete means
// every resource actually charged is listed once and settlement still holds.
struct Payment {
    Id session{}, request{}, command{}, queue{}, order{}, payer{}, posting{};
    std::optional<std::uint32_t> day{};
    std::span<const Charge> debits{};
    bool complete{};
};

// Read the original formation's fleet separately from the ship's assignment.
// Members are generation-aware live ship keys, never design ids or orders.
struct Roster {
    Id session{}, country{}, formation{}, fleet{};
    std::optional<std::uint32_t> day{};
    std::span<const Id> members{};
    bool complete{};
};

// Each receipt is a cumulative view of one linked order, on the owner thread.
// sequence increases at capture, including within a tick. Repeat the full
// payment on every later observation. Only the verified insertion may be omitted.
// command identifies the executing record, not the original C++ object.
struct Receipt {
    Mandate mandate{};
    Id sequence{}, request{}, command{}, order{}, payer{}, orderFleet{};
    Plan actual{};
    std::optional<QueueChange> insertion{};
    std::optional<Payment> payment{};
    Id completedOrder{}, ship{}, shipDesign{}, shipOwner{}, shipController{}, assignedFleet{};
    bool completed{}, rosterConfirmed{};
    // Absolute game days within mandate.session. Day zero is valid. No
    // fallback to the host clock or to the date of an unrelated event.
    std::optional<std::uint32_t> observedDay{}, completionDay{};
    std::optional<Roster> roster{};
};
enum class Stage { unrelated, unverified, conflicting, queued, paid, built, joined };
} // namespace sihai::navy
