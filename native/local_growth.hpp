#pragma once
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string_view>
#include <type_traits>

// The map is per observer. Neither rule accepts a fleet, an empire, a target
// name/handle or a stock score. IDs in the adapter are for joining receipts.
namespace sihai::growth {
using Id = std::uint32_t;
constexpr Id invalid = UINT32_MAX;
constexpr std::size_t limit = 256;
enum Context : unsigned { cautious=1, outward=2, setback=4 };
enum Feature : unsigned { uncertain=1, risky=2, habitable=4, passage=8 };

struct View {
    unsigned own{}, open{}, traits{};
    bool valid() const noexcept {
        // An approach to a surveyed habitat has a visible exit to it.
        // Unknown, unsafe, or immediately habitable sites cannot stack it.
        return own && own<=31 && open<=31 &&
               (traits<=7 || (traits==passage && open>=1 && open<=2));
    }
    bool operator==(const View&) const noexcept = default;
};

// Facts about the same system may differ by observer. The script emits
// 5 bits for each count, plus a presence bit (zero is a valid open count).
struct Perception {
    Id seen{}, fog{}, risk{}, colony{}, route{}, guarded{}, seeks{}, setbacks{};
    std::array<Id,5> home{}, foreign{};
    // A local receipt number, opaque to both policies. It is unique only
    // in this observer's new game and retires at the first build callback.
    std::array<Id,10> receiptBits{};
    Id numbered{}, retiredSites{};
    void note(std::string_view prefix, Id bit, bool system) noexcept {
        if (prefix.size()!=4 || !bit || (bit&(bit-1))) return;
        if (!system) {
            if (prefix=="shps") guarded|=bit;
            if (prefix=="shpe") seeks|=bit;
            if (prefix=="shpd") setbacks|=bit;
        } else if (prefix=="shzk") numbered|=bit;
        else if (prefix=="shzl") retiredSites|=bit;
        else if (prefix.starts_with("shz") && prefix[3]>='a' && prefix[3]<='j')
            receiptBits[prefix[3]-'a']|=bit;
        else if (prefix=="shlo") seen|=bit;
        else if (prefix=="shlu") fog|=bit;
        else if (prefix=="shlr") risk|=bit;
        else if (prefix=="shlh") colony|=bit;
        else if (prefix=="shli") route|=bit;
        else if (prefix[3]>='a' && prefix[3]<='e') {
            auto i=prefix[3]-'a';
            if (prefix.starts_with("shl")) home[i]|=bit;
            if (prefix.starts_with("shn")) foreign[i]|=bit;
        }
    }
    unsigned receipt(Id bit) const noexcept {
        if (!(numbered&bit) || (retiredSites&bit) || (bit&(bit-1))) return 0;
        unsigned n=0;
        for (unsigned i=0; i<receiptBits.size(); ++i)
            if (receiptBits[i]&bit) n|=1u<<i;
        return n;
    }
    View geography(Id bit) const noexcept {
        if (!(seen&bit) || (bit&(bit-1))) return {};
        View v;
        for (unsigned i=0; i<home.size(); ++i) {
            if (home[i]&bit) v.own|=1u<<i;
            if (foreign[i]&bit) v.open|=1u<<i;
        }
        v.traits=unsigned(bool(fog&bit)) | (unsigned(bool(risk&bit))<<1)
                 | (unsigned(bool(colony&bit))<<2) | (unsigned(bool(route&bit))<<3);
        return v;
    }
    unsigned posture(Id bit) const noexcept {
        return unsigned(bool(guarded&bit)) | (unsigned(bool(seeks&bit))<<1)
               | (unsigned(bool(setbacks&bit))<<2);
    }
};

// A scout can profit from resolving uncertainty. Never give a scout
// credit for resources or habitability it has not yet surveyed.
struct Survey {
    static constexpr bool accepts(View v) { return !(v.traits & (habitable|passage)); }
    static constexpr int value(View v, unsigned p) {
        const int breadth=std::min(v.open,3u), overlap=std::min(v.own-1,2u);
        const int c=bool(p&cautious), e=bool(p&outward), d=bool(p&setback);
        const int information=(2+e)*breadth+(4+2*e)*bool(v.traits&uncertain);
        return information+(1+c+d)*overlap-(4+2*c+2*d)*bool(v.traits&risky);
    }
};

// An outpost is a commitment. Measure the change in known exposed lanes,
// not a ratio. One known way forward is not proof of a global cut vertex.
struct Outpost {
    static constexpr bool accepts(View) { return true; }
    // Only confirmed, habitable sites qualify. The offline benchmark pins
    // its previous valuation explicitly for paired comparisons.
    static constexpr int value(View v, unsigned p, unsigned habitat=10) {
        const int delta=int(v.open)-int(v.own);
        const int c=bool(p&cautious), e=bool(p&outward), d=bool(p&setback);
        const bool fog=v.traits&uncertain;
        // One lane costs 2. Three points prefer a confirmed approach
        // over saving a single lane, never two. A cautious explorer
        // breaks equal-cost ties only. A recent defeat suspends credit.
        const int opportunity=(v.traits==passage && e && !d) ? (c ? 1 : 3) : 0;
        return opportunity+int(habitat)*bool(v.traits&habitable)-(2+c+d)*delta
               -(2+c-e)*fog-(5+2*c+2*d-e)*bool(v.traits&risky);
    }
};

struct Entry { Id system; View view; std::size_t source; int score; };

// Original encounter order only breaks exact ties. The entire decision is
// local to this invocation. Never keep an engine pointer across callbacks.
template<class Rule, std::size_t Max=limit>
struct Ballot {
    std::array<Entry,Max> rows;
    std::size_t size{}, best{};
    bool immediate{};
    bool add(Id system, View v, std::size_t source, unsigned persona) noexcept {
        if (size>=Max || system==invalid || persona>7 || !v.valid() || !Rule::accepts(v))
            return false;
        for (std::size_t i=0; i<size; ++i)
            if (rows[i].system==system || rows[i].source==source) return false;
        // A second station is speculative. Where the legal menu already
        // contains a direct prospect, no route premium applies. Recompute
        // once at most, so neither enumeration order nor an early partial
        // winner can decide which observations count.
        if constexpr (std::is_same_v<Rule,Outpost>) {
            if (!immediate && (v.traits&habitable)) {
                immediate=true;
                best=0;
                for (std::size_t i=0;i<size;++i) {
                    auto prior=rows[i].view;
                    prior.traits&=~passage;
                    rows[i].score=Rule::value(prior,persona);
                    if (rows[i].score>rows[best].score) best=i;
                }
            }
        }
        auto rated=v;
        if (immediate) rated.traits&=~passage;
        const int score=Rule::value(rated,persona);
        if (!size || score>rows[best].score) best=size;
        rows[size++]={system,v,source,score};
        return true;
    }
    const Entry* winner() const noexcept { return size>=2 ? &rows[best] : nullptr; }
    bool tied() const noexcept {
        for (std::size_t i=0; i<size; ++i)
            if (i!=best && rows[i].score==rows[best].score) return true;
        return false;
    }
};

// A treatment only ranks a fully observed shortlist. Partial shortlists
// are still useful for measuring the coverage of the control. Never let
// missing information become an implicit penalty on a distant system.
template<std::size_t Width>
inline bool order(std::byte* data, std::size_t n, const Ballot<Survey>& list) noexcept {
    if (!data || n>limit || list.size!=n || !list.winner() || list.tied()) return false;
    std::array<std::size_t,limit> idx;
    for (std::size_t i=0;i<n;++i) {
        if (list.rows[i].source!=i) return false;
        idx[i]=i;
    }
    std::sort(idx.begin(),idx.begin()+n,[&](auto i,auto j) {
        int a=list.rows[i].score, b=list.rows[j].score;
        return a==b ? i<j : a>b;
    });
    std::array<std::byte,Width*limit> sorted;
    for (std::size_t i=0;i<n;++i)
        std::memcpy(sorted.data()+Width*i,data+Width*idx[i],Width);
    std::memcpy(data,sorted.data(),Width*n);
    return true;
}
} // namespace sihai::growth
