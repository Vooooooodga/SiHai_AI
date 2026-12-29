// Local valuation only: no access to global map data or uncharted yields.
namespace value247 {
using post243::Leader;
using post243::Pair;
using post243::Comparisons;
struct Test {
    const char* name;
    int up,down;
    constexpr int doubled(unsigned p) const {
        // Recent defeat suppresses the expansion premium. A double penalty
        // would count the same defensive posture twice in the habitat term.
        const bool expand=(p&g::outward) && !(p&g::setback);
        const bool defend=p&(g::cautious|g::setback);
        return expand==defend ? 20 : (expand ? 20+up : 20-down);
    }
};
constexpr Test chosen{"S2.5",5,5};
constexpr Test tests[]={{"S1",2,2},{"S2",4,4},{"S3",6,6},{"A32",6,4},chosen};
constexpr std::size_t count=std::size(tests);
constexpr int score(g::View v,unsigned p,int h2) {
    return 2*g::Outpost::value(v,p,10)+(h2-20)*bool(v.traits&g::habitable);
}
// Frozen probes for the two strict crossovers. The rival is a safe infill.
constexpr g::View infill{2,0,0},wideSite{1,5,g::habitable},narrowSite{1,2,g::habitable};
static_assert(score(wideSite,g::outward,20)<score(infill,g::outward,20));
static_assert(score(wideSite,g::outward,chosen.doubled(g::outward))>score(infill,g::outward,20));
static_assert(score(narrowSite,g::cautious,20)>score(infill,g::cautious,20));
static_assert(score(narrowSite,g::cautious,chosen.doubled(g::cautious))<score(infill,g::cautious,20));
template<int h2>
struct Rule : Habitat<10> {
    static int value(g::View v,unsigned p) { return score(v,p,h2); }
};
constexpr int low=14,baseIndex=20-low;
template<std::size_t... I>
constexpr auto makePlays(std::index_sequence<I...>) {
    std::array<post243::RulePlay,sizeof...(I)> plays{&run<Rule<int(I)+low>,Habitat<10>>...};
    plays[baseIndex]=&run<Habitat<10>,Habitat<10>>;
    return plays;
}
constexpr auto play=makePlays(std::make_index_sequence<26-low+1>{});

struct Receipts {
    int menus{},mixed{},changed{},strict{},gain{},pass{},extraTie{},ties{},originalTies{};
    int clear{},clearStrict{},originalPersona{},revisedPersona{};
    double cost{};
    void compare(const Menu& menu,unsigned p,int choice,int h2) {
        Leader original,revised,control,neutral;
        int n=0,offers=0;
        bool known=true;
        for (auto& c:menu) if (c.charted) {
            ++n;
            bool hab=c.facts.traits&g::habitable;
            offers+=hab;
            known&=!(c.facts.traits&(g::uncertain|g::risky));
            original.test(c,Habitat<10>::value(c.facts,p));
            revised.test(c,score(c.facts,p,h2));
            control.test(c,Control::value(c.facts,0));
            neutral.test(c,Habitat<10>::value(c.facts,0));
        }
        auto* a=original.winner(control);
        auto* b=revised.winner(control);
        check(n && a->star==choice);
        if (n<2) return;
        ++menus;
        if (!offers || offers==n) {
            check(a==b && original.tie==revised.tie);
            return;
        }
        ++mixed;
        clear+=known;
        originalPersona+=!original.tie && !neutral.tie && original.best!=neutral.best;
        revisedPersona+=!revised.tie && !neutral.tie && revised.best!=neutral.best;
        ties+=revised.tie;
        originalTies+=original.tie;
        if (a==b) return;
        ++changed;
        bool before=a->facts.traits&g::habitable,after=b->facts.traits&g::habitable;
        gain+=after&&!before;
        pass+=before&&!after;
        extraTie+=after==before;
        if (!original.tie && !revised.tie) {
            ++strict;
            clearStrict+=known;
            check(before!=after && (h2>20)==after);
            // Difference in the candidate's newly exposed known lanes.
            cost+=int(b->facts.open)-int(b->facts.own)-int(a->facts.open)+int(a->facts.own);
        }
    }
    void print(const Test& t,unsigned p) const {
        check(mixed && gain+pass+extraTie==changed);
        std::printf("%s p%u H%g menus=%d mixed=%d changed=%d strict=%d(%.2f%%) "
                    "take/defer/other=%d/%d/%d clear=%d/%d dLanes=%+.2f "
                    "persona=%d->%d ties=%d->%d\n",
                    t.name,p,t.doubled(p)/2.,menus,mixed,changed,strict,100.*strict/mixed,
                    gain,pass,extraTie,clearStrict,clear,strict?cost/strict:0.,
                    originalPersona,revisedPersona,originalTies,ties);
    }
};

void experiment(std::string_view confirm,bool wide) {
    const bool held=!confirm.empty();
    const int start=held?97:1, end=held?128:16;
    std::printf("seeds %d..%d extraVisibility=%d\n",start,end,wide);
    auto active=[&](std::size_t r){return !held || tests[r].name==confirm;};
    Audit base,trial;
    base.wide=trial.wide=wide;
    Receipts events[count][8];
    Comparisons stats[count][8];
    for (int seed=start;seed<=end;++seed) {
        Pair block[count][8];
        for (int kind=0;kind<3;++kind) {
            auto m=generate(seed,kind);
            for (int seat=0;seat<P;++seat) for (bool reverse:{false,true}) {
                // Same rivals for all eight versions of this focal seat.
                int rotation=(seed+kind+P-seat)%P;
                for (int p=0;p<8;++p) {
                    base.focalPosture=trial.focalPosture=p;
                    base.inspect=[&](const Menu& menu,unsigned posture,int original) {
                        check(posture==unsigned(p));
                        for (std::size_t r=0;r<count;++r) if (active(r))
                            events[r][p].compare(menu,p,original,tests[r].doubled(p));
                    };
                    Outcome result[std::size(play)];
                    bool ran[std::size(play)]{};
                    result[baseIndex]=play[baseIndex](m,seat,rotation,3,reverse,base,true);
                    ran[baseIndex]=true;
                    for (std::size_t r=0;r<count;++r) if (active(r)) {
                        int i=tests[r].doubled(p)-low;
                        check(i>=0 && i<int(std::size(play)));
                        if (!ran[i]) {
                            result[i]=play[i](m,seat,rotation,3,reverse,trial,true);
                            ran[i]=true;
                        }
                        stats[r][p].pooled.add(result[baseIndex],result[i]);
                        block[r][p].add(result[baseIndex],result[i]);
                    }
                }
            }
        }
        for (std::size_t r=0;r<count;++r) if (active(r))
            for (int p=0;p<8;++p) stats[r][p].block(block[r][p]);
    }
    for (std::size_t r=0;r<count;++r) if (active(r))
        for (int p=0;p<8;++p) {
            if (events[r][p].changed) check(tests[r].doubled(p)!=20);
            events[r][p].print(tests[r],p);
            if (tests[r].doubled(p)!=20) stats[r][p].print(tests[r].name,p,held);
        }
}

int study(std::string_view confirm) {
    if (!confirm.empty() && confirm!=chosen.name) {
        std::fprintf(stderr,"Confirmation seeds are reserved for %s\n",chosen.name);
        return 2;
    }
    experiment(confirm,false);
    if (!confirm.empty()) experiment(confirm,true);
    return 0;
}
} // namespace value247
