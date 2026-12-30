// Same costs and same public observations for all arms. No engine commands.
// An outpost provisionally chosen now will reveal its other neighbours in
// the next snapshot. A survey can examine one *different* route in advance.
namespace scouting {
enum Scan {Local, Calendar, Decisive, Idle, Selective};
struct Trail {
    int tests{},indifferent{},diverted{};
    int contacts{},near{},far{},paid{},opened{},hits{};
};
constexpr unsigned safeMask=g::risky|g::uncertain;
bool possible(const Candidate& c) {
    return c.charted && c.facts.traits==0 && c.facts.open>=1 && c.facts.open<=2;
}

// The two roles see the same menu. Only the survey choice can change here.
// Build, scout and candidate IDs only denote identity, never value.
Mask investigate(const Menu& menu,unsigned explorer,unsigned builder,int build,int scout,
                 Scan mode,Trail& stats) {
    const auto active=std::find_if(menu.begin(),menu.end(),[&](auto& c){return c.star==build;});
    check(active!=menu.end() && active->charted);
    const auto blank=Mask{};
    if (mode==Local || (explorer&g::setback) || (builder&g::setback)) return blank;
    if (scout<0) {
        if (mode!=Idle && mode!=Selective) return blank;
        // No competing local assignment. Start with the frontier that
        // is opening anyway. The owner of the target may change next turn.
        if (!(active->facts.traits&safeMask) && active->facts.open<=2 &&
            active->beyondUncharted.any()) {
            return active->beyondUncharted;
        }
        return blank;
    }
    if (mode==Idle || !(explorer&g::outward) || !(builder&g::outward)) return blank;
    auto base=[&](auto& c){
        auto v=c.facts;
        if (c.beyondHabitable.any() && possible(c)) v.traits=g::passage;
        return g::Outpost::value(v,builder);
    };
    // If today's station succeeds, which search results could still turn
    // a non-leading approach into a strict winner at the next comparison?
    int best=-10000, n=0,leaders=0;
    for (auto& c:menu) if (c.charted && c.star!=build) {
        if (c.facts.traits&g::habitable) return blank;
        ++n;
        if (base(c)>best) { best=base(c); leaders=0; }
        if (base(c)==best) ++leaders;
    }
    if (n<2) return blank;
    ++stats.tests;
    int gain=0;
    Mask eligible;
    for (auto& c:menu) if (c.star!=build && possible(c) && !c.beyondHabitable.any()) {
        auto candidates=c.beyondUncharted & ~active->beyondUncharted;
        if (candidates.none() || (best==base(c) && leaders==1)) continue;
        auto hypothetical=c.facts;
        hypothetical.traits=g::passage;
        int change=g::Outpost::value(hypothetical,builder)-best;
        if (change<=0) continue;
        // One result applies to every approach to the same system. All
        // uncredited eligible approaches get the same builder bonus. A
        // peer already as good therefore blocks a strict win on that exit,
        // even when it is today's leader and not itself worth a detour.
        for (const auto& peer:menu) {
            if (peer.star==c.star || peer.star==build || !possible(peer) ||
                peer.beyondHabitable.any() || base(peer)<base(c)) continue;
            candidates&=~peer.beyondUncharted;
        }
        if (candidates.none()) continue;
        if (change>gain) { gain=change; eligible.reset(); }
        if (change==gain) eligible|=candidates;
    }
    if (!gain) ++stats.indifferent;
    return eligible;
}


void fixture() {
    Owner owner; owner.fill(-1); owner[0]=0;
    Map m{};
    std::iota(m.order.begin(),m.order.end(),0);
    m.links[0]={1,2}; m.links[1]={0}; m.links[2]={0};
    Mask seen=sight(m.links,owner,0);
    auto unknown=observe(m,owner,0,seen,{},{},{});
    m.links[2].push_back(3); m.links[3].push_back(2);
    check(unknown==observe(m,owner,0,seen,{},{},{}));
    check(unknown==observe(m,owner,0,seen,{},Mask{}.set(3),{}));
    auto partial=observe(m,owner,0,seen,Mask{}.set(2),{},{});
    check(partial[1].facts.traits==g::uncertain);
    // Two visible rivals arrive in different order. Only the result of
    // investigating beyond the worse approach can break the ranking.
    Menu menu{{1,true,{1,1,0}},{2,true,{1,1,0}},{3,true,{1,2,0}},{4,false,{1,1,0}}};
    menu[0].beyondUncharted.set(5); menu[2].beyondUncharted.set(6);
    Trail s;
    auto probe=[&](int scout,unsigned p=2,unsigned b=2,Scan mode=Selective){
        return investigate(menu,p,b,1,scout,mode,s);
    };
    check(probe(4)==Mask{}.set(6) && probe(-1)==Mask{}.set(5));
    // A single survey reveals a destination to every approach. The
    // current leader gains too, and two equal approaches stay tied.
    menu[1].beyondUncharted.set(6);
    check(probe(4).none());
    menu[2].facts.open=1;
    check(probe(4).none());
    menu[2].facts.open=2;
    menu[2].beyondUncharted.set(7);
    check(probe(4)==Mask{}.set(7)); // only the unshared exit can change the order
    menu[1].beyondUncharted.reset(6);
    menu[2].beyondUncharted.reset(7);
    check(probe(4,0).none() && probe(4,2,3).none() && probe(4,6).none());
    check(probe(-1,2,2,Decisive).none());
    menu[2].facts.traits=g::risky; check(probe(4).none());
    menu[2].facts.traits=g::uncertain; check(probe(4).none());
    menu[2].facts.traits=0;
    menu[1].facts.traits=g::habitable; check(probe(4).none());
    menu[1].facts.traits=0;
    std::reverse(menu.begin(),menu.end());
    check(probe(4)==Mask{}.set(6));
    // No competing local assignment or second approach.
    menu={{1,true,{1,1,0}}};
    menu[0].beyondUncharted.set(5);
    check(probe(-1)==Mask{}.set(5));

    // Oracle: score the entire local engineering menu before and after a
    // hypothetical survey of one common exit. Toggle its membership in
    // each of three approaches and vary their open and owned lane counts.
    for (unsigned builder:{2u,3u}) for (unsigned bits=0;bits<512;++bits) {
        Menu options{{1,true,{1,1,0}},{2,false,{1,1,0}}};
        g::Ballot<g::Outpost,3> before,after;
        for (unsigned i=0;i<3;++i) {
            const unsigned fields=bits>>(3*i);
            g::View v{1+(fields&1),1+((fields>>1)&1),0};
            options.push_back({int(3+i),true,v});
            check(before.add(3+i,v,i,builder));
            if (fields&4) {
                options.back().beyondUncharted.set(6);
                v.traits=g::passage;
            }
            check(after.add(3+i,v,i,builder));
        }
        bool decisive=!after.tied() && (before.tied() || before.winner()->system!=after.winner()->system);
        check(investigate(options,2,builder,1,2,Selective,s).test(6)==decisive);
    }
}

Outcome trial(const Map& m,int seat,bool reverse,unsigned explorer,unsigned builder,
              Scan mode,bool credit,bool travel,Trail& stats) {
    Audit a;
    a.focalPosture=int(builder);
    a.surveyPosture=int(explorer);
    a.wide=true;
    a.localPassage=true;
    a.permitIdleSurvey=mode==Idle || mode==Selective;
    a.extraTravel=travel;
    route250::Counts station;
    opportunity249::Log l;
    std::vector<opportunity249::Receipt> visits;
    a.openingRoute=[&](const Menu& menu,unsigned p,int turn,int old,Mask&) {
        check(p==builder);
        if (!credit) return old;
        return route250::decision(menu,p,old,turn,station);
    };
    int nextSurvey=2;
    a.inquiry=[&](const Menu& menu,unsigned e,unsigned b,int turn,int build,int scout) {
        check(e==explorer && b==builder);
        Mask ask;
        // Preserve the periodic comparison. For endogenous choice,
        // spending a slot starts the cooldown, passing spends nothing.
        if (turn<nextSurvey || (travel && turn==rounds)) return ask;
        if (mode==Calendar) {
            if (turn%4!=2 || scout<0) return ask;
            check(opportunity249::chooseRoute(menu,b,turn,build,ask,opportunity249::Paid,l,visits)==build);
        } else ask=investigate(menu,e,b,build,scout,mode,stats);
        if (ask.any()) nextSurvey=turn+4;
        return ask;
    };
    auto o=run<Habitat<10>,Habitat<10>>(m,seat,(2+P-seat)%P,3,reverse,a,true);
    check(a.probes==rounds && o.remote<=rounds/4 && o.surveys+o.travel<=rounds);
    if (mode==Idle) check(o.idleUsed==o.remote);
    if (mode==Local) check(o.remote==0 && station.changed==0);
    check(!station.lostImmediate);
    stats.contacts+=o.actualContact-o.contactBefore;
    stats.near+=o.surveys-o.remote;
    stats.far+=o.remote;
    stats.paid+=o.remote-o.idleUsed;
    stats.diverted+=int(station.changed);
    for (auto& entry:station.choices) {
        if (o.completed[entry.star]!=entry.time) continue;
        ++stats.opened;
        bool got=false;
        for (int j=0;j<N;++j) if (entry.beyond[j]) {
            check(o.remoteAt[j] && o.remoteAt[j]<entry.time);
            got|=o.completed[j]>entry.time;
        }
        stats.hits+=got;
    }
    return o;
}

constexpr int panels=11;
const char* titles[panels]={"schedule","decisive","idle","select","credit","withhold","vsSchedule","vsIdle",
                              "decisiveVsCalendar","decisiveWithoutCredit","decisiveUse"};
void series(int first,unsigned explorer,unsigned builder,bool travel) {
    using Summary=post243::Comparisons;
    Summary groups[panels];
    Trail count[8]{};
    // Each map, home system and enumeration order is identical across arms.
    for (int seed=first;seed<first+32;++seed) {
        post243::Pair paired[panels];
        for (int family=0;family<3;++family) {
            const Map m=generate(seed,family);
            for (int seat=0;seat<P;++seat) for (bool reverse:{false,true}) {
                // Arm 0 cannot have a second-hop reward. Verify on the
                // same map with that term independently enabled.
                Outcome o[7];
                auto pair=[&](int k,int before,int after) {
                    paired[k].add(o[before],o[after]);
                    groups[k].pooled.add(o[before],o[after]);
                };
                o[0]=trial(m,seat,reverse,explorer,builder,Local,false,travel,count[0]);
                auto checkOnly=trial(m,seat,reverse,explorer,builder,Local,true,travel,count[1]);
                check(o[0].completed==checkOnly.completed && o[0].surveys==checkOnly.surveys);
                for (int k=1;k<=4;++k) {
                    o[k]=trial(m,seat,reverse,explorer,builder,Scan(k),true,travel,count[k+1]);
                    pair(k-1,0,k);
                }
                o[5]=trial(m,seat,reverse,explorer,builder,Selective,false,travel,count[6]);
                o[6]=trial(m,seat,reverse,explorer,builder,Decisive,false,travel,count[7]);
                pair(4,5,4);
                pair(5,0,5);
                pair(6,1,4);
                pair(7,3,4);
                pair(8,1,2);
                pair(9,0,6);
                pair(10,6,2);
                if (!(explorer&g::outward) || (explorer&g::setback))
                    check(o[2].remote==0 && o[0].completed==o[2].completed);
            }
        }
        for (int i=0;i<panels;++i) groups[i].block(paired[i]);
    }
    std::printf("profile scout=%u post=%u travel=%d seeds=%d..%d contactsMissed=%d\n",
                explorer,builder,1+int(travel),first,first+31,count[0].contacts);
    for (int k=1;k<=6;++k) {
        auto& s=count[k+1];
        check(s.indifferent<=s.tests && s.paid>=0 && s.paid<=s.far);
        std::printf("  arm%d near=%d far=%d displaced=%d idleUsed=%d strict=%d built=%d thenB=%d considered=%d unchanged=%d\n",
                  k,s.near,s.far,s.paid,s.far-s.paid,s.diverted,s.opened,s.hits,s.tests,s.indifferent);
    }
    for (int i=0;i<panels;++i) groups[i].print(titles[i],builder,true);
}
int study(bool confirm) {
    fixture();
    for (bool travel:{false,true}) {
        series(confirm?353:321,2,2,travel);
        if (confirm) {
            series(353,0,2,travel);
            series(353,3,3,travel);
            series(353,0,0,travel);
            series(353,1,1,travel);
            series(353,6,6,travel);
        }
    }
    return 0;
}
} // namespace scouting
