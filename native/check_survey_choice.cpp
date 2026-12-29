// Deterministic test of the same policy and row move used in the trial.
// No game, engine headers, native plugin or simulated engine addresses.
#include "survey_choice.hpp"
#include <cassert>
#include <cstdio>
#include <limits>

namespace sc = sihai::survey_choice;
using sc::Option;
using Id = sc::Id;

static void expect_rejection(const Option* rows, std::size_t n, unsigned state,
                             const char* why) {
    const auto d = sc::compare(rows,n,state);
    assert(!d.may_select() && d.reason && std::strcmp(why,d.reason) == 0);
}

static int multiplier(unsigned terrain, unsigned state) {
    // Independent truth table. Bits 1, 2 and 4 on the country mean
    // cautious, outward and recent defeat. Columns are terrain 0/1/3/5/7.
    static constexpr int matrix[][5] = {
        {8,9,10,9,10}, {8,9,12,9,12}, {8,9,10,11,12}, {8,9,12,11,12},
        {8,9,12,9,12}, {8,9,12,9,12}, {8,9,12,9,12},  {8,9,12,9,12}
    };
    return matrix[state][(terrain+1)/2];
}

int main() {
    Option two[]{{10,100,5,false},{20,85,3,true}};
    for (unsigned state : {0u,1u,2u,6u}) {
        const auto d = sc::compare(two,2,state);
        assert(d.valid && d.neutral == 0 && d.proposal == 1);
        assert(d.may_select() == (state == 1 || state == 6));
        std::printf("state=%u A=%lld B=%lld winner=%u\n",state,
                    static_cast<long long>(sc::utility(two[0],state)),
                    static_cast<long long>(sc::utility(two[1],state)),two[d.leader].system);
    }
    int checks = 0;
    for (unsigned actor=0; actor<8; ++actor)
        for (unsigned a : {0u,1u,3u,5u,7u})
            for (unsigned b : {0u,1u,3u,5u,7u})
                for (int price=-1; price<=100; ++price) {
                    Option rows[]{{10,100,a,false},{20,price,b,true}};
                    auto wins = [&](unsigned state) {
                        return price*multiplier(b,state) > 100*multiplier(a,state);
                    };
                    const auto d = sc::compare(rows,2,actor);
                    assert(d.valid && d.proposal == 1);
                    assert(d.neutral == wins(0) && d.leader == wins(actor));
                    assert(d.may_select() == wins(actor));
                    ++checks;
                }

    Option three[]{{10,100,1,false},{20,90,3,true},{30,85,5,false}};
    expect_rejection(three,3,0,"local_tie");
    expect_rejection(three,3,2,"other_local");
    assert(sc::compare(three,3,1).may_select());
    expect_rejection(nullptr,1,1,"invalid_span");
    expect_rejection(two,0,1,"invalid_span");
    expect_rejection(two,257,1,"invalid_span");
    expect_rejection(two,2,8,"invalid_span");
    expect_rejection(two,1,1,"absent");
    two[0].nominated = true;
    expect_rejection(two,1,1,"agreed");
    expect_rejection(two,2,1,"ambiguous");
    two[0].nominated = false;
    two[1].system = 10;
    expect_rejection(two,2,1,"ambiguous");
    two[1].system = UINT32_MAX;
    expect_rejection(two,2,1,"sequence");
    two[1] = Option{20,101,3,true};
    expect_rejection(two,2,1,"sequence");
    two[1] = Option{20,95,2,true};
    expect_rejection(two,2,1,"sequence");
    two[1] = Option{20,95,0,true};
    expect_rejection(two,2,1,"missing_map");
    two[1] = Option{20,0,3,true};
    expect_rejection(two,2,1,"too_far");
    two[0].score = std::numeric_limits<std::int32_t>::max();
    two[1].score = two[0].score - 1;
    assert(sc::compare(two,2,1).may_select());
    std::array<Option,sc::limit> full{};
    for (Id i=0; i<full.size(); ++i) full[i]={i,100,1,false};
    full.back().terrain=3;
    full.back().nominated=true;
    const auto result=sc::compare(full.data(),full.size(),1);
    assert(result.may_select() && result.leader == sc::limit-1);
    // Keep every byte in the winning row and the order of every other row.
    using Row=std::array<unsigned char,16>;
    std::array<Row,sc::limit> original{};
    for (unsigned i=0; i<original.size(); ++i)
        for (unsigned k=0; k<16; ++k) original[i][k]=(i^k);
    for (std::size_t j=1; j<sc::limit; ++j) {
        auto changed=original;
        sc::promote<16>(reinterpret_cast<std::byte*>(&changed),j);
        assert(changed.front()==original[j]);
        for (std::size_t i=1; i<sc::limit; ++i)
            assert(changed[i]==original[i<=j ? i-1 : i]);
    }
    std::printf("%d rank pairs, 255 stable moves and rejection cases passed.\n",checks);
}
