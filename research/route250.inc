// Test the exact two-hop rule in the experimental C++ ballot against the same
// ballot with the extra survey fact removed. No special survey or build order.
namespace route250 {
struct Counts {
    unsigned opportunities{},changed{},lostImmediate{},excess{},built{},converted{},also{};
    unsigned draws{},games{},unique{},entered{},residual{};
    struct Entry { int time,star; Mask beyond; };
    std::vector<Entry> choices;
};

int decision(const Menu& menu,unsigned p,int old,int turn,Counts& stats) {
    g::Ballot<g::Outpost,N> extended,prior;
    bool available=false;
    const Candidate* current=nullptr;
    for (auto& c:menu) if (c.charted) {
        auto v=c.facts;
        if (c.star==old) current=&c;
        if (c.beyondHabitable.any() && !(v.traits&g::habitable)) {
            check(!v.traits && v.open<=2 && v.open);
            v.traits=g::passage;
            available=true;
        }
        check(prior.add(c.star,c.facts,prior.size,p));
        check(extended.add(c.star,v,extended.size,p));
    }
    check(current && prior.size);
    if (!available || !extended.winner()) return old;
    ++stats.opportunities;
    if (extended.immediate) {
        for (unsigned i=0;i<extended.size;++i)
            check(extended.rows[i].score==prior.rows[i].score);
        return old;
    }
    auto next=extended.winner();
    auto leader=std::find_if(menu.begin(),menu.end(),[&](auto& c){return next->system==unsigned(c.star);});
    check(leader!=menu.end() && leader->charted);
    // This experiment uses the existing simple local control to resolve a
    // tie, just as run(...,keep=true) does for the old C++ ballot.
    if (extended.tied()) {
        ++stats.draws;
        Choices ignore;
        int control=choose<Control>(menu,true,p,ignore,false);
        stats.residual+=control!=old;
        return control;
    }
    if (leader->star==old) return old;
    check(!leader->facts.traits && leader->beyondHabitable.any());
    ++stats.changed;
    stats.lostImmediate+=bool(current->facts.traits&g::habitable);
    stats.excess+=depth248::delta(*leader)>depth248::delta(*current)+1;
    stats.unique+=!prior.tied();
    stats.choices.push_back({turn,leader->star,leader->beyondHabitable});
    return leader->star;
}

int study() {
    // Same rivals and geography under each intervention. These 32 seeds
    // were not used for the original two-hop opportunity experiment.
    for (unsigned persona : {0u,1u,2u,3u,6u}) {
        post243::Comparisons result;
        Counts counts;
        for (int seed=289;seed<=320;++seed) {
            post243::Pair paired;
            for (int family=0;family<3;++family) {
                const auto m=generate(seed,family);
                for (int seat=0;seat<P;++seat) for (bool reversed:{false,true}) {
                    Outcome w[2];
                    const auto seen=counts.opportunities, changed=counts.changed, other=counts.residual;
                    for (int treatment:{0,1}) {
                        Audit audit;
                        audit.focalPosture=int(persona);
                        audit.wide=true;
                        audit.localPassage=true;
                        opportunity249::Log scans;
                        std::vector<opportunity249::Receipt> observations;
                        audit.openingRoute=[&](const Menu& menu,unsigned p,int turn,int old,Mask& request) {
                            check(p==persona);
                            // Both branches use the same paid survey policy.
                            int ref=opportunity249::chooseRoute(menu,p,turn,old,request,
                                opportunity249::Paid,scans,observations);
                            check(ref==old);
                            return treatment ? decision(menu,p,old,turn,counts) : old;
                        };
                        w[treatment]=run<Habitat<10>,Habitat<10>>(m,seat,(2+P-seat)%P,3,reversed,audit,true);
                        check(audit.probes==rounds && w[treatment].remote<=rounds/4);
                    }
                    if (counts.changed==changed && counts.residual==other)
                        check(w[0].completed==w[1].completed && w[0].remoteAt==w[1].remoteAt);
                    counts.entered+=counts.opportunities!=seen;
                    counts.games+=counts.changed!=changed;
                    for (const auto& e:counts.choices) {
                        bool held=false,held0=false;
                        for (int i=0;i<N;++i) if (e.beyond[i]) {
                            check(w[1].remoteAt[i] && w[1].remoteAt[i]<e.time);
                            if (w[1].completed[i]>e.time) {
                                held=true;
                                held0|=w[0].owned[i];
                            }
                        }
                        if (w[1].completed[e.star]==e.time) {
                            counts.built++;
                            counts.converted+=held;
                            counts.also+=held0;
                        }
                    }
                    counts.choices.clear();
                    paired.add(w[0],w[1]);
                    result.pooled.add(w[0],w[1]);
                }
            }
            result.block(paired);
        }
        if (!(persona&g::outward) || (persona&g::setback))
            check(!counts.changed && !counts.residual);
        check(!counts.lostImmediate);
        std::printf("p%u gamesReady=%u gamesChanged=%u roundsReady=%u changed=%u unique=%u "
                    "losesImmediate=%u extraOverOne=%u draws=%u tieChanged=%u built=%u thenB=%u alsoB=%u\n",
                    persona,counts.entered,counts.games,counts.opportunities,counts.changed,counts.unique,
                    counts.lostImmediate,counts.excess,counts.draws,counts.residual,
                    counts.built,counts.converted,counts.also);
        result.print("two-hop",persona,true);
    }
    return 0;
}
} // namespace route250
