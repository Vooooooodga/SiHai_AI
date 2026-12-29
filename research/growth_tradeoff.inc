// Paired habitat-reward experiment. Uses growth_world243.cpp's actual world,
// observations, ballots and interventions. Split by seed, never by seat.
struct BoundedDelta : Habitat<6> {
    static int value(g::View v,unsigned profile) {
        // Limit just the known-lane imbalance to [-2,2]. The scorer uses
        // these two counts only through their difference.
        v.own=std::min(v.own,v.open+2);
        v.open=std::min(v.open,v.own+2);
        return Habitat<6>::value(v,profile);
    }
};

struct TrialSummary {
    Stats s;
    int sites16{},opportunities{},passed{},risk{},contact{},offered{},deferred{},never{};
    void add(const Outcome& result,bool matched) {
        s.add(result,matched,0,0);
        if (matched) sites16+=result.habitats16;
        opportunities+=result.opportunities;
        passed+=result.passed;
        risk+=result.knownRisk;
        contact+=result.actualContact;
        offered+=int(result.offered.count());
        deferred+=int(result.deferred.count());
        never+=int((result.deferred & ~result.owned).count());
    }
    void print(const char* group,const char* variant) const {
        double built=s.end-s.runs;
        check(s.matched && built>0 && opportunities && s.sc.multiple && s.pc.multiple);
        std::printf("%-7s %-6s %4d %4d %6.3f %5.3f %5.3f %5.3f %6.3f %5.3f "
                    "%6.2f %5.2f %5.2f %5.3f %5.2f %5.2f %5.2f %5.3f %5.3f %5.3f\n",
                    group,variant,s.runs,s.matched,s.edges/s.matched,s.sites/s.matched,
                    s.depth/s.matched,sites16/double(s.matched),s.end/s.runs,s.habitats/s.runs,
                    100.*passed/opportunities,100.*risk/built,100.*contact/built,s.lost/s.runs,
                    100.*s.sc.persona/s.sc.multiple,100.*s.pc.persona/s.pc.multiple,
                    100.*s.pc.tied/s.pc.multiple,offered/double(s.runs),
                    deferred/double(s.runs),never/double(s.runs));
    }
};

struct MapComparison {
    int gain{},equal{},loss{},moreEdges{},lessDepth{},moreContact{},smaller{};
    void add(const TrialSummary& a,const TrialSummary& base) {
        check(a.s.matched>0 && a.s.matched==base.s.matched && a.s.runs==base.s.runs);
        gain+=a.s.habitats>base.s.habitats;
        equal+=a.s.habitats==base.s.habitats;
        loss+=a.s.habitats<base.s.habitats;
        moreEdges+=a.s.edges>base.s.edges;
        lessDepth+=a.s.depth<base.s.depth;
        moreContact+=a.contact*(base.s.end-base.s.runs)>base.contact*(a.s.end-a.s.runs);
        smaller+=a.s.end<base.s.end;
    }
};

int tradeoff(std::string_view selection,bool everyone=false) {
    // Fit and confirmation keep all three opponents at H6. The separate
    // all-country comparison explicitly varies opponents as well.
    constexpr struct {
        const char* name;
        decltype(&run<>) play;
        bool wholeWorld=false;
        int arm=3;
    } variants[]={{"H6",&run<>},{"H8",&run<Habitat<8>>},{"H10",&run<Habitat<10>>},
                  {"H12",&run<Habitat<12>>},{"safe",&run<Habitat<12,true>>},
                  {"cap",&run<BoundedDelta>},{"base6",&run<>,true,0},
                  {"all10",&run<Habitat<10>,Habitat<10>>,true}};
    constexpr int K=sizeof(variants)/sizeof(variants[0]);
    const bool confirm=!selection.empty();
    std::vector<int> active{0};
    for (int i=1;i<K;++i)
        if (variants[i].wholeWorld==everyone && (!confirm || variants[i].name==selection))
            active.push_back(i);
    if (active.size()==1) { std::puts("Expected H8, H10, H12, safe or cap"); return 2; }
    const int first=confirm ? seeds/2+1 : 1, last=confirm || everyone ? seeds : seeds/2;
    std::printf("Seeds %d..%d, %d maps, ties keep control choice.\n",first,last,(last-first+1)*3);
    Audit audit;
    TrialSummary total[K],profile[P][K],family[3][K];
    MapComparison comparison[K];
    for (int kind=0;kind<3;++kind) for (int seed=first;seed<=last;++seed) {
        const auto map=generate(seed,kind);
        TrialSummary perMap[K];
        for (int rotation=0;rotation<P;++rotation) for (int focal=0;focal<P;++focal) {
            Outcome trials[K][2];
            bool matched=true;
            for (int v : active) for (int rev=0;rev<2;++rev) {
                trials[v][rev]=variants[v].play(map,focal,rotation,variants[v].arm,rev,audit,true);
                matched&=trials[v][rev].owned.count()>=checkpoint;
            }
            for (int v : active) for (const auto& o : trials[v]) {
                total[v].add(o,matched);
                perMap[v].add(o,matched);
                profile[(rotation+focal)%P][v].add(o,matched);
                family[kind][v].add(o,matched);
            }
        }
        for (int v : active) if (v) comparison[v].add(perMap[v],perMap[0]);
    }
    check(audit.hidden && audit.unknown && audit.probes==total[0].s.runs*int(active.size())*rounds);
    std::printf("Hidden-state invariance checks %d\n",audit.probes);
    std::puts("group variant runs matched edges16 sites16 depth16 hab16 T60 hab60 "
              "passed% risk% contact% lost personaS% personaP% tieP% offered deferred notOwned");
    for (int v : active) total[v].print("all",variants[v].name);
    const char* traits[]={"neutral","care","outward","setback"};
    const char* kinds[]={"sparse","dense","grouped"};
    for (int k=0;k<P;++k) for (int v : active) profile[k][v].print(traits[k],variants[v].name);
    for (int k=0;k<3;++k) for (int v : active) family[k][v].print(kinds[k],variants[v].name);
    for (int v : active) if (v) {
        const auto& c=comparison[v];
        std::printf("%-6s vs H6 maps: hab60 gain/equal/loss=%d/%d/%d moreEdges=%d lessDepth=%d "
                    "moreContact=%d smaller=%d\n",variants[v].name,c.gain,c.equal,c.loss,
                    c.moreEdges,c.lessDepth,c.moreContact,c.smaller);
    }
    return 0;
}
