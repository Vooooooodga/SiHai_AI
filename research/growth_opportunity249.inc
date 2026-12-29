// Engineering value of a surveyed, habitable system beyond the chosen outpost.
// Compare observation, investigation, and use of the investigation separately.
namespace opportunity249 {
enum Mode { Narrow, Visible, Paid, Credit, Local, Indirect, Count };
struct Receipt { int choice,turn; Mask destinations; bool flipped; };
struct Log {
    int turns{},multiple{},pending{},available{},natural{},eligible{},switched{},extraLane{};
    int scans{},remote{},built{},converted{},overrideBuilt{},overrideConverted{},alsoControl{};
    int games{},gamesSeen{},gamesSwitched{};
    Mask distinct;
    int opportunities{};
    void print(const char* name) const {
        std::printf("%s games=%d turns=%d multi=%d pending=%d ready=%d natural=%d "
                    "eligible=%d switched=%d extraLane=%d gamesReady=%d gamesSwitched=%d\n",
                    name,games,turns,multiple,pending,available,natural,eligible,switched,extraLane,
                    gamesSeen,gamesSwitched);
        std::printf("  surveys=%d near=%d far=%d uniqueReady=%d builtA=%d thenB=%d "
                    "flippedBuiltA=%d thenB=%d sameBunderPaid=%d\n",scans,scans-remote,remote,opportunities,
                    built,converted,overrideBuilt,overrideConverted,alsoControl);
    }
};

int chooseRoute(const Menu& menu,unsigned profile,int turn,int original,Mask& request,
                Mode mode,Log& log,std::vector<Receipt>& orders) {
    const auto current=std::find_if(menu.begin(),menu.end(),[&](auto& c){return c.star==original;});
    check(current!=menu.end() && current->charted);
    auto score=[&](auto& c){return Habitat<10>::value(c.facts,profile);};
    auto open=[](auto& c){return depth248::delta(c);};
    auto safe=[](auto& c){return !(c.facts.traits & (g::risky|g::uncertain));};
    auto opportunity=[&](const Candidate& c){
        // The player ballot treats a direct settlement first. Never give
        // that approach both the habitat value and the second-step credit.
        return mode==Indirect && (c.facts.traits&g::habitable) ? Mask{} : c.beyondHabitable;
    };
    bool uncharted=false,habitable=false,tie=false;
    int size=0,top=score(*current);
    const Candidate *survey=nullptr,*candidate=nullptr;
    for (auto& c:menu) if (c.charted) {
        ++size;
        top=std::max(top,score(c));
        uncharted|=c.beyondUncharted.any();
        const auto far=opportunity(c);
        habitable|=far.any();
        log.distinct|=far;
        if (!safe(c)) continue;
        // Investigate a promising alternative, not a destination that the
        // incumbent outpost already opens. No yield is known for this survey.
        if ((c.beyondUncharted & ~current->beyondUncharted).any() &&
            (!survey || score(c)>score(*survey))) survey=&c;
        if (!far.any() || open(c)>open(*current)+1) continue;
        if ((current->facts.traits&g::habitable) && !(c.facts.traits&g::habitable)) continue;
        if (!candidate || score(c)>score(*candidate)) { candidate=&c; tie=false; }
        else if (score(c)==score(*candidate)) tie=true;
    }
    ++log.turns;
    log.multiple+=size>1;
    log.pending+=uncharted;
    log.available+=habitable;
    log.natural+=opportunity(*current).any();
    if (mode>=Paid && turn%4==2 && survey)
        request=survey->beyondUncharted & ~current->beyondUncharted;
    bool flip=false;
    // A boolean opportunity covers at most one extra known lane (2 points
    // for outward). It never stacks, and competing routes must have a leader.
    if (profile==g::outward && candidate && !tie && opportunity(*current).none() &&
        score(*candidate)+2>=top) {
        ++log.eligible;
        if (mode>=Credit) {
            ++log.switched;
            log.extraLane+=open(*candidate)>open(*current);
            flip=true;
        }
    }
    const auto& next=flip?*candidate:*current;
    if (opportunity(next).any())
        orders.push_back({next.star,turn,opportunity(next),flip});
    return next.star;
}

void measure(Log& log,const Outcome& out,const Outcome& paid,const std::vector<Receipt>& orders) {
    check(out.remote<=rounds/4 && out.surveys<=rounds && out.surveys>=out.remote);
    ++log.games;
    log.scans+=out.surveys;
    log.remote+=out.remote;
    log.opportunities+=int(log.distinct.count());
    for (int b=0;b<N;++b) if (log.distinct[b]) check(out.remoteAt[b]);
    log.distinct.reset();
    for (auto& r:orders) {
        for (int b=0;b<N;++b) if (r.destinations[b])
            check(out.remoteAt[b] && out.remoteAt[b]<r.turn);
        if (out.completed[r.choice]!=r.turn) continue; // no credit for later victory
        ++log.built;
        log.overrideBuilt+=r.flipped;
        bool acquired=false,common=false;
        for (int b=0;b<N;++b) if (r.destinations[b] && out.completed[b]>r.turn) {
            acquired=true;
            common|=paid.owned[b];
        }
        log.converted+=acquired;
        log.overrideConverted+=r.flipped && acquired;
        log.alsoControl+=r.flipped && common;
    }
}

void fixture() {
    // A and F sit one hop from home. B is only accessible through A.
    constexpr int H=0,A=1,B=2,F=3;
    Map m{};
    std::iota(m.order.begin(),m.order.end(),0);
    m.links[H]={A,F}; m.links[A]={H,B}; m.links[B]={A}; m.links[F]={H};
    Owner owner;
    owner.fill(-1); owner[H]=0;
    Mask chart,exits;
    chart.set(A).set(F);
    exits.set(B);
    auto inspect=[&](Mask visible,bool local=false) {
        auto seen=sight(m.links,owner,0);
        auto menu=observe(m,owner,0,seen,chart,m.habitable,visible,local);
        Audit guard;
        guard.localPassage=local;
        guard.verify(m,owner,0,seen,chart,menu,visible);
        return menu;
    };
    auto pick=[&](const Menu& list,unsigned p,Mode mode=Credit) {
        Log log;
        Mask request;
        std::vector<Receipt> orders;
        return chooseRoute(list,p,2,F,request,mode,log,orders);
    };
    m.habitable.set(B);
    check(pick(inspect({}),g::outward)==F); // unknown
    auto before=inspect(exits);
    check(pick(before,g::outward)==F && before.front().beyondUncharted[B]);
    m.habitable.reset(B);
    check(before==inspect(exits)); // visible but uncharted
    chart.set(B);
    check(pick(inspect(exits),g::outward)==F); // uninhabitable
    m.habitable.set(B);
    check(pick(inspect(exits),g::outward)==A);
    check(pick(inspect(exits),g::outward|g::setback)==F);
    m.habitable.set(F);
    check(pick(inspect(exits),g::outward)==F); // never sacrifice a known direct site
    m.habitable.set(A);
    check(pick(inspect(exits,true),g::outward,Local)==A);
    check(pick(inspect(exits,true),g::outward,Indirect)==F);
    m.habitable.reset(A);
    m.habitable.reset(F);
    check(pick(inspect(exits,true),g::outward,Indirect)==A);
    owner[B]=1;
    check(pick(inspect(exits),g::outward)==F); // taken
    owner[B]=-1;
    check(pick(inspect(exits,true),g::outward)==A);
    // A foreign neighbour of B beyond current sight must not affect A.
    constexpr int X=4,Y=5,Z=6;
    m.links[B].push_back(X); m.links[X].push_back(B);
    owner[X]=1;
    check(pick(inspect(exits,true),g::outward)==A);
    exits.set(X);
    check(pick(inspect(exits),g::outward)==A);
    check(pick(inspect(exits,true),g::outward)==F);
    owner[X]=-1;
    check(pick(inspect(exits,true),g::outward)==A);
    auto offers=[&](Mask visible,bool local) {
        auto list=inspect(visible,local);
        check(list.front().star==A);
        return list.front().beyondHabitable.test(B);
    };
    m.links[A].push_back(Y); m.links[Y].push_back(A);
    check(!offers(exits,true)); // one unknown exit from A
    exits.set(Y);
    check(offers(exits,true)); // exactly two known non-owned neighbours
    owner[Y]=1;
    check(!offers(exits,true)); // threat to A
    owner[Y]=-1;
    m.links[A].push_back(Z); m.links[Z].push_back(A); exits.set(Z);
    check(offers(exits,false) && !offers(exits,true)); // third exposed lane
    m.links[A]={H,B}; m.links[Y].clear(); m.links[Z].clear();
    m.links[H].push_back(B); m.links[B].push_back(H);
    check(pick(inspect(exits),g::outward)==F); // adjacent already
    check(pick(inspect(exits,true),g::outward)==F);
}

int study(bool local=false) {
    fixture();
    const int first=local?225:193;
    std::printf("Seeds %d..%d, H10, outward focal seat, same three rivals.\n",first,first+31);
    Log log[Count];
    constexpr const char* names[]={"oneHop","visible","paid","credit","local","indirect"};
    constexpr Mode left[]={Visible,Paid,Visible,Paid,Credit,Visible,Paid,Local,Visible};
    constexpr Mode right[]={Paid,Credit,Credit,Local,Local,Local,Indirect,Indirect,Indirect};
    constexpr const char* comparisons[]={"survey only","route given survey","combined",
                                         "local given survey","local vs credit","local combined",
                                         "indirect given survey","indirect vs local","indirect combined"};
    constexpr auto pairs=std::size(comparisons);
    static_assert(pairs==std::size(left) && pairs==std::size(right) && std::size(names)==Count);
    const auto n=local?pairs:3;
    post243::Comparisons result[pairs];
    for (int seed=first;seed<first+32;++seed) {
        post243::Pair block[pairs];
        for (int kind=0;kind<3;++kind) {
            auto m=generate(seed,kind);
            for (int seat=0;seat<P;++seat) for (bool reverse:{false,true}) {
                Outcome worlds[Count];
                for (auto mode:{Narrow,Visible,Paid,Credit,Local,Indirect}) {
                    if (!local && mode>=Local) continue;
                    auto& record=log[mode];
                    const int ready=record.available,switched=record.switched;
                    std::vector<Receipt> orders;
                    Audit audit;
                    audit.wide=mode!=Narrow;
                    audit.localPassage=mode>=Local;
                    audit.openingRoute=[&](const Menu& menu,unsigned p,int t,int old,Mask& request) {
                        check(p==g::outward);
                        return chooseRoute(menu,p,t,old,request,mode,record,orders);
                    };
                    auto& out=worlds[mode];
                    out=run<Habitat<10>,Habitat<10>>(m,seat,(2+P-seat)%P,3,reverse,audit,true);
                    check(audit.probes==rounds);
                    if (mode<=Visible) check(record.available==0 && out.remote==0);
                    if (mode==Narrow) check(record.pending==0);
                    if (mode>=Credit && record.switched==switched)
                        check(out.completed==worlds[Paid].completed && out.remoteAt==worlds[Paid].remoteAt);
                    record.gamesSeen+=record.available!=ready;
                    record.gamesSwitched+=record.switched!=switched;
                    measure(record,out,worlds[Paid],orders);
                }
                for (std::size_t i=0;i<n;++i) {
                    auto& a=worlds[left[i]];
                    auto& b=worlds[right[i]];
                    result[i].pooled.add(a,b);
                    block[i].add(a,b);
                }
            }
        }
        for (std::size_t i=0;i<n;++i) result[i].block(block[i]);
    }
    for (int i=0;i<(local?Count:Local);++i) log[i].print(names[i]);
    for (std::size_t i=0;i<n;++i) result[i].print(comparisons[i],g::outward,true);
    return 0;
}
} // namespace opportunity249
