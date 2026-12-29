// Study only. H10 is untouched. The selector receives a local menu with
// one additional integer: owned border stations losing their final exit.
namespace depth248 {
void mark(Menu& menu,const Lanes& links,Mask owned,Mask seen) {
    for (auto& c:menu) if (c.charted) {
        check(seen[c.star] && !owned[c.star]);
        c.retired=0;
        for (int j:links[c.star]) if (seen[j] && owned[j]) {
            bool sealed=true;
            for (int k:links[j]) {
                check(seen[k]); // every lane from our own station is observable
                if (k!=c.star && !owned[k]) sealed=false;
            }
            c.retired+=sealed;
        }
        check(c.retired<=int(c.facts.own));
    }
}
int delta(const Candidate& c) { return int(c.facts.open)-int(c.facts.own); }
int posts(const Candidate& c) {
    // One unknown outlet suffices: it cannot lead to an owned station.
    return int(bool(c.facts.open || (c.facts.traits&g::uncertain)))-c.retired;
}

struct Log {
    int multiple{},ties{},eligible{},moved{},fog{},zero{},change{},sameDegree{},hab{};
    // stress=true is a diagnostic negative control, used only for outward.
    int rank(const Menu& menu,unsigned p,int original,bool stress,bool requireKnown=false) {
        auto score=[p](const Candidate& c){return Habitat<10>::value(c.facts,p);};
        auto site=std::find_if(menu.begin(),menu.end(),[&](auto& c){return c.star==original;});
        check(site!=menu.end() && site->charted);
        const int prior=score(*site);
        int count=0,top=0;
        bool homogeneous=true;
        const Candidate* best=&*site;
        bool unresolved=false;
        for (auto& c:menu) if (c.charted) {
            ++count;
            if (score(c)>prior) homogeneous=false; // original fallback isn't on top
            if (score(c)!=prior) continue;
            ++top;
            if (delta(c)!=delta(*site) || c.facts.traits!=site->facts.traits)
                homogeneous=false;
            if (c.star==original) continue;
            if (posts(c)==posts(*best)) unresolved=true;
            else if (stress ? posts(c)>posts(*best) : posts(c)<posts(*best)) {
                best=&c;
                unresolved=false;
            }
        }
        multiple+=count>1;
        ties+=top>1;
        if (top<2 || !homogeneous || (requireKnown && (site->facts.traits&g::uncertain))) return original;
        ++eligible;
        if (unresolved || best->star==original) return original;
        check(delta(*best)==delta(*site) && best->facts.traits==site->facts.traits);
        ++moved;
        bool partial=site->facts.traits&g::uncertain;
        fog+=partial;
        zero+=!partial && delta(*site)==0;
        sameDegree+=!partial && best->facts.own==site->facts.own;
        hab+=bool(site->facts.traits&g::habitable);
        change+=posts(*best)-posts(*site);
        return best->star;
    }
    void print(unsigned p,const char* label) const {
        std::printf("%s p%u multiple=%d fallbackEqual=%d eligible=%d moved=%d fog=%d exactZero=%d "
                    "exactSameDegree=%d bothHab=%d postDelta=%d\n",
                    label,p,multiple,ties,eligible,moved,fog,zero,sameDegree,hab,change);
    }
};

// In a controlled graph, corridor X and hub Y have equal local costs.
// Both X and Y can see their external neighbors. Only Y retires B and C.
void fixture() {
    constexpr int A=0,B=1,C=2,X=3,Y=4,U=5,V=6,W=7;
    Map m{};
    std::iota(m.order.begin(),m.order.end(),0);
    auto edge=[&](int i,int j){m.links[i].push_back(j);m.links[j].push_back(i);};
    for (int j:{B,C,X,Y,U,V,W}) edge(A,j);
    for (int j:{B,C,U,V,W}) edge(Y,j);
    edge(X,U);
    Owner owner;
    owner.fill(-1);
    Mask chart,owned;
    chart.set(X).set(Y);
    for (int i:{A,B,C}) { owner[i]=0; owned.set(i); }
    auto seen=sight(m.links,owner,0);
    auto menu=observe(m,owner,0,seen,chart,{},{}); mark(menu,m.links,owned,seen);
    Log record;
    for (auto& c:menu) if (c.charted) {
        auto next=owned;
        next.set(c.star);
        const Shape before=shape(m.links,owned),after=shape(m.links,next);
        check(delta(c)==0 && before.edges==after.edges);
        check(posts(c)==(c.star==X ? 1 : -1) && posts(c)==after.sites-before.sites);
    }
    for (unsigned p=0;p<8;++p) {
        check(record.rank(menu,p,X,false)==Y);
        check(record.rank(menu,p,Y,false)==Y);
    }
    std::reverse(menu.begin(),menu.end());
    check(record.rank(menu,g::outward,X,false)==Y);
    // Keep X and Y's degrees and costs. Now only X can retire a border.
    constexpr int D=8;
    owner[D]=0; owned.set(D);
    m.links={};
    edge(A,B); edge(B,C); edge(C,D); edge(A,X); edge(X,U);
    edge(B,U); edge(C,V); edge(D,W);
    for (int j:{B,C,D,U,V,W}) edge(Y,j);
    seen=sight(m.links,owner,0);
    menu=observe(m,owner,0,seen,chart,{},{}); mark(menu,m.links,owned,seen);
    check(record.rank(menu,g::outward,Y,false)==X);
    for (const auto& c:menu) if (c.charted) {
        auto next=owned;
        next.set(c.star);
        check(delta(c)==0 && posts(c)==(c.star==X ? 0 : 1));
        check(posts(c)==shape(m.links,next).sites-shape(m.links,owned).sites);
    }
    // A residual tie keeps the original. A habitat difference or a
    // better-scoring third option must not become a border override.
    Menu tied{{X,true,{1,1,0}},{Y,true,{1,1,0},0,1},{V,true,{1,1,0},0,1}};
    check(record.rank(tied,0,X,false)==X);
    tied.back().facts.traits|=g::habitable;
    check(record.rank(tied,0,X,false)==X);
    tied.pop_back();
    for (auto& c:tied) c.facts.traits|=g::uncertain;
    check(record.rank(tied,0,X,false,true)==X);
    check(record.rank(tied,0,X,false,false)==Y);
}

struct Group {
    Log log;
    post243::Comparisons contrasts;
    int divergent{},opportunityCost{},opportunityGain{};
    void add(post243::Pair& block,const Outcome& reference,const Outcome& result) {
        contrasts.pooled.add(reference,result);
        block.add(reference,result);
        divergent+=reference.owned!=result.owned;
        opportunityCost+=int((reference.offered & ~result.offered).count());
        opportunityGain+=int((result.offered & ~reference.offered).count());
    }
    void print(unsigned p,const char* label) const {
        log.print(p,label);
        std::printf("divergent=%d lostOffers=%d newOffers=%d\n",divergent,opportunityCost,opportunityGain);
        contrasts.print(label,p,true);
    }
};

void experiment(bool wide,bool requireKnown) {
    constexpr int stretch=8;
    const int first=requireKnown?161:129;
    std::printf("seeds=%d..%d extraVisibility=%d\n",first,first+31,wide);
    Group group[stretch+1];
    post243::Comparisons pooled;
    Audit control,variant;
    control.wide=variant.wide=wide;
    for (int seed=first;seed<first+32;++seed) {
        post243::Pair blocks[stretch+1];
        post243::Pair all;
        for (int kind=0;kind<3;++kind) {
            auto map=generate(seed,kind);
            for (int seat=0;seat<P;++seat) for (bool reverse:{false,true}) {
                auto rotation=(seed+kind+P-seat)%P;
                for (int p=0;p<8;++p) {
                    control.focalPosture=variant.focalPosture=p;
                    constexpr auto play=&run<Habitat<10>,Habitat<10>>;
                    auto base=play(map,seat,rotation,3,reverse,control,true);
                    auto compare=[&](int arm) {
                        auto& g=group[arm];
                        const int before=g.log.moved;
                        variant.breakTie=[&](const Menu& menu,unsigned role,int chosen) {
                            check(role==unsigned(p));
                            return g.log.rank(menu,role,chosen,arm==stretch,requireKnown);
                        };
                        auto tested=play(map,seat,rotation,3,reverse,variant,true);
                        if (before==g.log.moved) check(tested.owned==base.owned && tested.offered==base.offered);
                        g.add(blocks[arm],base,tested);
                        if (arm!=stretch) {
                            pooled.pooled.add(base,tested);
                            all.add(base,tested);
                        }
                    };
                    compare(p);
                    if (!requireKnown && p==int(g::outward)) compare(stretch);
                }
            }
        }
        for (int i=0;i<stretch;++i) group[i].contrasts.block(blocks[i]);
        if (!requireKnown) group[stretch].contrasts.block(blocks[stretch]);
        pooled.block(all);
    }
    for (int p=0;p<stretch;++p) group[p].print(p,"min");
    if (!requireKnown) group[stretch].print(g::outward,"max");
    std::puts("Pooled across all 8 postures, one paired mean per seed");
    pooled.print(requireKnown?"known":"all",8,true);
}
int study(bool requireKnown) {
    fixture();
    experiment(false,requireKnown);
    if (!requireKnown) experiment(true,false);
    return 0;
}
} // namespace depth248
