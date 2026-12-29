// Conditional role comparisons on frozen H10 menus, then paired trajectories.
// Study-only local rules, each reuses the production H10 terms. Half-points
// are exact integers by doubling the entire score. No extra world facts.
namespace post243 {
template<int halfSteps,bool cautiousPenalty=false,bool clearOnly=false>
struct Route : Habitat<10> {
    static constexpr int bonus(g::View v,unsigned p) {
        const int count=int(std::min(2u,v.open));
        if (clearOnly && (v.traits&g::uncertain)) return 0;
        if (p&(g::cautious|g::setback)) return cautiousPenalty ? -2*count : 0;
        return (p&g::outward) && !(v.traits&g::risky) ? halfSteps*count : 0;
    }
    static int value(g::View v,unsigned p) {
        return 2*Habitat<10>::value(v,p)+bonus(v,p);
    }
};

struct Leader {
    const Candidate* best{};
    int score{};
    bool tie{};
    void test(const Candidate& c,int v) {
        if (!best || v>score) { best=&c; score=v; tie=false; }
        else if (v==score) tie=true;
    }
    const Candidate* winner(const Leader& fallback) const { return tie ? fallback.best : best; }
};

struct Decisions {
    int menus{},changed{},strict{},ruleChanged{},ruleStrict{},lost{},gained{};
    void add(const Leader& control,const Leader& neutral,const Leader& base,const Leader& rule) {
        ++menus;
        const auto* next=rule.winner(control);
        const auto* old=base.winner(control);
        if (next!=neutral.winner(control)) {
            ++changed;
            strict+=!rule.tie && !neutral.tie;
        }
        if (next!=old) {
            ++ruleChanged;
            ruleStrict+=!rule.tie && !base.tie;
            const bool h=next->facts.traits&g::habitable,was=old->facts.traits&g::habitable;
            gained+=h&&!was; lost+=!h&&was;
        }
    }
    void print(const char* tag,unsigned p,const char* section) const {
        check(menus>0);
        std::printf("menu %-4s p%u %-5s n=%d persona=%d(%.2f%%) strict=%d(%.2f%%) "
                    "vsH10=%d unique=%d lose/gain=%d/%d\n",
                    tag,p,section,menus,changed,100.*changed/menus,strict,100.*strict/menus,
                    ruleChanged,ruleStrict,lost,gained);
    }
};

struct Panel {
    Decisions all,clear;
    template<class Rule>
    void record(const Menu& menu,unsigned p,int choice) {
        Leader fallback,neutral,base,rule;
        bool safe=true;
        int size=0;
        for (auto& c:menu) if (c.charted) {
            ++size;
            safe&=!(c.facts.traits&(g::risky|g::uncertain));
            fallback.test(c,Control::value(c.facts,0));
            neutral.test(c,Habitat<10>::value(c.facts,0));
            base.test(c,Habitat<10>::value(c.facts,p));
            rule.test(c,Rule::value(c.facts,p));
        }
        check(size && choice==base.winner(fallback)->star);
        if (size==1) return;
        all.add(fallback,neutral,base,rule);
        if (safe) {
            clear.add(fallback,neutral,base,rule);
            if (p==g::outward) check(base.winner(fallback)==neutral.winner(fallback));
        }
    }
};

struct Pair {
    OpeningStats arms[2];
    int offered[2]{};
    int gain{},same{},loss{};
    void add(const Outcome& a,const Outcome& b) {
        bool both=a.owned.count()>=checkpoint && b.owned.count()>=checkpoint;
        arms[0].add(a,both); arms[1].add(b,both);
        offered[0]+=int(a.offered.count()); offered[1]+=int(b.offered.count());
        gain+=b.habitats>a.habitats; same+=b.habitats==a.habitats; loss+=b.habitats<a.habitats;
    }
};

struct Comparisons {
    using S=OpeningStats;
    static constexpr int fields[]={S::Held,S::Size,S::Edges,S::Border,S::Depth,S::Contacts,S::Wait};
    static constexpr const char* names[]={"hab","size","edge","site","depth","contact","wait"};
    double sum[S::Count]{},square[S::Count]{};
    int n{};
    Pair pooled;
    void block(const Pair& pair) {
        ++n;
        for (int k:fields) {
            double d=pair.arms[1].avg(k)-pair.arms[0].avg(k);
            sum[k]+=d; square[k]+=d*d;
        }
    }
    void print(const char* tag,unsigned p,bool confirm) const {
        std::printf("paired %s p%u n=%d match=%d habitats W/D/L=%d/%d/%d\n",
                    tag,p,pooled.arms[0].runs,pooled.arms[0].matched,pooled.gain,pooled.same,pooled.loss);
        if (confirm) std::printf("  offered %.4f -> %.4f\n",
                pooled.offered[0]/double(pooled.arms[0].runs),pooled.offered[1]/double(pooled.arms[1].runs));
        for (std::size_t i=0;i<std::size(fields);++i) {
            int k=fields[i];
            double d=sum[k]/n;
            double hw=2.04*std::sqrt(std::max(0.,square[k]-n*d*d)/(n*(n-1)));
            if (confirm) std::printf("  %-7s %.4f -> %.4f %+8.4f [%+8.4f,%+8.4f]\n",names[i],
                                  pooled.arms[0].avg(k),pooled.arms[1].avg(k),d,d-hw,d+hw);
            else std::printf(" %s=%+.4f",names[i],d);
        }
        if (!confirm) std::puts("");
    }
};

using RulePlay=decltype(&run<>);
using Inspect=void (Panel::*)(const Menu&,unsigned,int);
struct CandidateRule {
    const char* name;
    RulePlay play;
    Inspect inspect;
    bool penalty;
};
template<class Rule>
constexpr CandidateRule option(const char* name,bool penalty=false) {
    return {name,&run<Rule,Habitat<10>>,&Panel::record<Rule>,penalty};
}
constexpr CandidateRule rules[]={
    option<Habitat<10>>("H10"), option<Route<2>>("E1"), option<Route<3>>("E1.5"),
    option<Route<4>>("E2"),option<Route<4,true>>("E2C",true),
    option<Route<3,false,true>>("K1.5"),option<Route<4,false,true>>("K2")
};
constexpr std::size_t count=std::size(rules);
bool active(std::size_t r,unsigned p,std::string_view confirm) {
    if (!r) return true;
    if (!confirm.empty() && confirm!=rules[r].name) return false;
    return p==g::outward || (rules[r].penalty && (p&(g::cautious|g::setback)));
}

void experiment(bool wide,std::string_view confirm) {
    const bool test=!confirm.empty();
    const int start=test ? 65 : 1, end=test ? 96 : 16;
    std::printf("H10 frozen menus, focal-only treatment, exits=%d seeds=%d..%d\n",wide,start,end);
    Audit audit,variant;
    audit.wide=variant.wide=wide;
    Panel panel[P][count];
    Comparisons results[P][count];
    for (int seed=start;seed<=end;++seed) {
        Pair block[P][count];
        for (int kind=0;kind<3;++kind) {
            auto m=generate(seed,kind);
            for (int rotation=0;rotation<P;++rotation) for (int seat=0;seat<P;++seat) {
                const int role=(seat+rotation)%P;
                const unsigned p=profiles[role];
                audit.inspect=[&](const Menu& menu,unsigned persona,int original) {
                    check(persona==p);
                    for (std::size_t r=0;r<count;++r) if (active(r,p,confirm))
                        (panel[role][r].*rules[r].inspect)(menu,p,original);
                };
                for (bool reverse:{false,true}) {
                    auto base=rules[0].play(m,seat,rotation,3,reverse,audit,true);
                    for (std::size_t r=1;r<count;++r) if (active(r,p,confirm)) {
                        auto trial=rules[r].play(m,seat,rotation,3,reverse,variant,true);
                        results[role][r].pooled.add(base,trial);
                        block[role][r].add(base,trial);
                    }
                }
            }
        }
        for (int i=0;i<P;++i) for (std::size_t r=1;r<count;++r)
            if (active(r,profiles[i],confirm)) results[i][r].block(block[i][r]);
    }
    for (int i=0;i<P;++i) for (std::size_t r=0;r<count;++r) if (active(r,profiles[i],confirm)) {
        auto& q=panel[i][r];
        q.all.print(rules[r].name,profiles[i],"all");
        if (q.clear.menus) q.clear.print(rules[r].name,profiles[i],"clear");
        if (r) results[i][r].print(rules[r].name,profiles[i],test);
    }
}

void counterexample() {
    constexpr g::View a{1,0,0},b{2,2,0};
    check(Habitat<10>::value(a,g::outward)>Habitat<10>::value(b,g::outward));
    check(Route<2>::value(a,g::outward)==Route<2>::value(b,g::outward));
    check(Route<3>::value(a,g::outward)<Route<3>::value(b,g::outward));
    for (auto p:profiles) if (p!=g::outward)
        check(Route<3>::value(a,p)>Route<3>::value(b,p));
    // Confirmed habitat B beats A for neutral, loses to A for cautious.
    constexpr g::View gap{1,4,g::habitable};
    check(Habitat<10>::value(a,0)<Habitat<10>::value(gap,0));
    check(Habitat<10>::value(a,g::cautious)>Habitat<10>::value(gap,g::cautious));
}
} // namespace post243

int postStudy(std::string_view confirm) {
    post243::counterexample();
    if (!confirm.empty() && std::none_of(post243::rules+1,std::end(post243::rules),
              [&](auto& rule){return rule.name==confirm;})) return 2;
    post243::experiment(false,confirm);
    post243::experiment(true,confirm);
    return 0;
}
