// Offline paired experiment. No game data, command submission or engine headers.
#include "../native/local_growth.hpp"
#include <bitset>
#include <cmath>
#include <cstdio>
#include <functional>
#include <numeric>
#include <random>
#include <stdexcept>
#include <utility>
#include <vector>

namespace g = sihai::growth;
namespace {
constexpr int side=12, N=side*side, P=4, rounds=60, checkpoint=16, seeds=32;
constexpr int homes[P]={26,33,110,117};
constexpr unsigned profiles[P]={0,g::cautious,g::outward,g::outward|g::setback};
using Mask=std::bitset<N>;
using Owner=std::array<int,N>;
using Lanes=std::array<std::vector<int>,N>;

void check(bool ok) {
    if (!ok) throw std::logic_error("Invalid observation, ranking or growth step");
}

struct Map {
    Lanes links;
    std::array<int,N> order;
    Mask habitable;
    std::array<std::array<std::array<unsigned char,P>,N>,rounds> priority;
};

Map generate(int seed,int kind) {
    std::mt19937 rng(seed);
    Map m;
    int x[N],y[N];
    const int gap=kind==2 ? 120 : 0;
    for (int i=0;i<N;++i) {
        x[i]=100*(i%side)+gap*(i%side/4)+int(rng()%65);
        y[i]=100*(i/side)+gap*(i/side/4)+int(rng()%65);
        m.habitable[i]=rng()%5==0;
    }
    auto distance=[&](int i,int j) {
        int dx=x[i]-x[j],dy=y[i]-y[j];
        return dx*dx+dy*dy;
    };
    auto connect=[&](int i,int j) {
        m.links[i].push_back(j);
        m.links[j].push_back(i);
    };
    // One spanning tree guarantees connectivity. Add short redundant routes
    // at two densities; kind 2 separates nine clusters by wider gaps.
    Mask used;
    std::array<int,N> cost,from;
    cost.fill(1000000000);
    cost[0]=0;
    for (int step=0;step<N;++step) {
        int i=-1;
        for (int j=0;j<N;++j)
            if (!used[j] && (i<0 || cost[j]<cost[i])) i=j;
        used.set(i);
        if (step) connect(i,from[i]);
        for (int j=0;j<N;++j) {
            int d=distance(i,j);
            if (!used[j] && d<cost[j]) { cost[j]=d; from[j]=i; }
        }
    }
    for (int i=0;i<N;++i) for (int j=0;j<i;++j) {
        unsigned draw=rng()%100;
        if (draw<(kind==0 ? 11u : 46u) && distance(i,j)<=176*176 &&
            std::find(m.links[i].begin(),m.links[i].end(),j)==m.links[i].end())
            connect(i,j);
    }
    std::iota(m.order.begin(),m.order.end(),0);
    for (int i=N-1;i>0;--i) std::swap(m.order[i],m.order[rng()%(i+1)]);
    // Pre-shuffle all four seats for each possible dispute, independent
    // of the bids. A cyclic seat order would favour some adjacent pairs.
    for (auto& turn : m.priority) for (auto& ranks : turn) {
        std::iota(ranks.begin(),ranks.end(),0);
        for (int i=P-1;i>0;--i) std::swap(ranks[i],ranks[rng()%(i+1)]);
    }
    return m;
}

struct Candidate {
    int star;
    bool charted;
    g::View facts;
    unsigned newSurveys{};
    int retired{};
    Mask beyondUncharted{},beyondHabitable{};
    bool operator==(const Candidate&) const noexcept = default;
};
using Menu=std::vector<Candidate>;
namespace depth248 { void mark(Menu&,const Lanes&,Mask,Mask); }

// Only the simulator and measurement functions have access to global facts.
// A known lane may exit the observable region. No facts about its endpoint.
Mask sight(const Lanes& links,const Owner& owner,int me) {
    Mask seen;
    for (int i=0;i<N;++i) if (owner[i]==me) {
        seen.set(i);
        for (int j : links[i]) seen.set(j);
    }
    return seen;
}

Menu observe(const Map& m,const Owner& owner,int me,Mask seen,Mask chart,Mask habitat,Mask exits,
             bool localPassage=false) {
    Menu menu;
    for (int i : m.order) {
        if (!seen[i] || owner[i]!=-1) continue;
        g::View v;
        unsigned newSurveys=0;
        Mask pending,confirmed;
        if (chart[i] && habitat[i]) v.traits|=g::habitable;
        for (int j : m.links[i]) {
            // No advance notice that a completely uncharted edge exists.
            // Charting either endpoint reveals the lane in this model;
            // ownership and danger require current observation separately.
            if (!seen[j] && !(chart[i] && exits[j])) {
                if (chart[i] || chart[j]) v.traits|=g::uncertain;
            }
            else if (owner[j]==me) ++v.own;
            else {
                ++v.open;
                if (owner[j]!=-1) v.traits|=g::risky;
                else if (!seen[j]) {
                    // Beyond ordinary reach but visible through an existing
                    // surveyed exit. The endpoint needs its own survey.
                    check(chart[i] && exits[j]);
                    if (!chart[j]) { ++newSurveys; pending.set(j); }
                    else if (habitat[j]) {
                        // The approach i and the remote system j have each
                        // been surveyed. Check neighbours of j only against
                        // the current visible set. Never reveal a third ring.
                        if (localPassage && std::any_of(m.links[j].begin(),m.links[j].end(),[&](int k){
                            return (seen[k] || exits[k]) && owner[k]>=0 && owner[k]!=me;
                        })) continue;
                        confirmed.set(j);
                    }
                }
            }
        }
        check(v.valid());
        if (localPassage && (v.open>2 || (v.traits&(g::uncertain|g::risky))))
            confirmed.reset();
        menu.push_back({i,chart[i],v,newSurveys,0,pending,confirmed});
    }
    return menu;
}

struct Audit {
    int probes{},hidden{},unknown{};
    bool opening{},probe{},wide{},delay{},oneSystem{};
    bool localPassage{}; // filters the engineering opportunity only
    std::function<void(const Menu&,unsigned,int)> inspect;
    int focalPosture=-1, surveyPosture=-1; // independent role controls
    bool permitIdleSurvey=false, extraTravel=false;
    std::function<Mask(const Menu&,unsigned,unsigned,int,int,int)> inquiry;
    std::function<int(const Menu&,unsigned,int)> breakTie;
    std::function<int(const Menu&,unsigned,int,int,Mask&)> openingRoute;
    void verify(const Map& m,Owner altered,int me,Mask seen,Mask chart,const Menu& actual,Mask exits) {
        // Change every unseen owner while preserving the observer's holdings,
        // plus all uncharted planet yields (including visible candidates).
        for (int i=0;i<N;++i) if (!seen[i] && !exits[i]) {
            altered[i]=altered[i]<0 ? (me+1)%P : -1;
            ++hidden;
        }
        for (auto& item : actual) unknown+=!item.charted;
        Mask other=m.habitable ^ ~chart;
        check(seen==sight(m.links,altered,me));
        check(actual==observe(m,altered,me,seen,chart,other,exits,localPassage));
        ++probes;
    }
};

// A deliberately simple local control, not an approximation of vanilla.
struct Control {
    static bool accepts(g::View v) { return v.valid(); }
    static int value(g::View v,unsigned) {
        return 6*bool(v.traits&g::habitable)-5*bool(v.traits&g::risky);
    }
};

// Pin the original H6 comparison even when the shipping habitat bonus
// changes. Every non-habitat term is still evaluated by the shared scorer.
template<int reward,bool safeOnly=false>
struct Habitat : g::Outpost {
    static int value(g::View v,unsigned profile) {
        const int bonus=safeOnly && (v.traits&g::risky) ? 6 : reward;
        return g::Outpost::value(v,profile,bonus);
    }
};
struct Choices { int multiple{},tied{},persona{}; };

template<class Rule>
int choose(const Menu& menu,bool post,unsigned profile,Choices& stats,bool keep) {
    g::Ballot<Rule,N> ballot;
    int neutral=-1,plain=0,control=-1,baseline=0;
    bool plainTie=false;
    for (const auto& c : menu) if (c.charted==post) {
        check(ballot.add(c.star,c.facts,ballot.size,profile));
        int value=Rule::value(c.facts,0);
        if (neutral==-1 || value>plain) { neutral=c.star; plain=value; plainTie=false; }
        else if (value==plain) plainTie=true;
        int score=Control::value(c.facts,0);
        if (control==-1 || score>baseline) { control=c.star; baseline=score; }
    }
    if (!ballot.size) return -1;
    if (ballot.size==1) return int(ballot.rows[0].system); // no decision to override
    const bool tie=ballot.tied();
    ++stats.multiple;
    stats.tied+=tie;
    // Apply exactly the same tie policy in the paired neutral check.
    int result=keep && tie ? control : int(ballot.winner()->system);
    stats.persona+=result!=(keep && plainTie ? control : neutral);
    return result;
}

struct Shape { double edges{},sites{},depth{}; };
Shape shape(const Lanes& links,Mask owned) {
    Shape result;
    const auto total=owned.count();
    bool first=true;
    while (owned.any()) {
        Mask border;
        for (int i=0;i<N;++i) if (owned[i]) {
            for (int j : links[i]) if (!owned[j]) {
                border.set(i);
                if (first) ++result.edges;
            }
        }
        check(border.any());
        if (first) result.sites=border.count();
        result.depth+=double(owned.count())/total;
        owned&=~border;
        first=false;
    }
    return result;
}

struct Outcome {
    Choices scout,post;
    Mask owned,offered,deferred;
    int halfway{},habitats{},conflicts{},lost{};
    int habitats16{},opportunities{},passed{},knownRisk{},actualContact{};
    Shape atSize;
    int surveyHab=rounds+1,firstHab=rounds+1,reroute{},old=-1,replacement=-1;
    bool options{};
    int surveys{},remote{},idleUsed{},contactBefore{},travel{};
    std::array<unsigned char,N> completed{},remoteAt{};
};

// At most one diversion before acquiring the first habitable system.
// Only unowned, actually visible exits count. Never break a top tie.
int scoutPost(const Menu& menu,int original,Outcome& out,bool probe,int turn) {
    if (out.reroute || out.habitats) return original;
    const auto site=std::find_if(menu.begin(),menu.end(),[&](auto& c){return c.star==original;});
    check(site!=menu.end() && site->charted);
    for (auto& c:menu) if (c.charted && (c.facts.traits&g::habitable)) return original;
    const Candidate* best=&*site;
    bool tied=false;
    for (auto& c:menu) if (c.charted && c.star!=original &&
                          !((site->facts.traits^c.facts.traits)&g::risky)) {
        out.options=true;
        if (c.newSurveys>best->newSurveys) { best=&c; tied=false; }
        else if (c.newSurveys==best->newSurveys) tied=true;
    }
    if (best->star==original || tied) return original;
    out.reroute=turn;
    out.old=original;
    out.replacement=best->star;
    return probe ? best->star : original;
}

template<class Focal=Habitat<6>,class Rivals=Habitat<6>>
Outcome run(const Map& m,int focal,int rotation,int arm,bool reverse,Audit& audit,bool keep) {
    Owner owner;
    owner.fill(-1);
    std::array<Mask,P> chart;
    for (int a=0;a<P;++a) owner[homes[a]]=a;
    Outcome out;
    out.owned.set(homes[focal]);
    int delayed=-1;
    for (int t=0;t<rounds;++t) {
        int scan[P],build[P];
        bool risk=false,contact=false;
        for (int a=0;a<P;++a) {
            unsigned profile=profiles[(a+rotation)%P];
            if (a==focal && audit.focalPosture>=0) profile=unsigned(audit.focalPosture);
            const int mode=a==focal ? arm : 3;
            Mask seen=sight(m.links,owner,a);
            // Extra local visibility is a separate, symmetric model assumption.
            // It only reveals immediate neighbors of completed surveys, never yields.
            const bool postTurn=t%2 && !(audit.delay && t==1);
            Mask exits;
            if (postTurn && audit.wide) for (int i=0;i<N;++i)
                if (seen[i] && chart[a][i] && owner[i]==-1)
                    for (int j:m.links[i]) exits.set(j);
            Menu menu=observe(m,owner,a,seen,chart[a],m.habitable,exits,a==focal && audit.localPassage);
            if (a==focal) {
                audit.verify(m,owner,a,seen,chart[a],menu,exits);
                if (reverse) std::reverse(menu.begin(),menu.end());
            }
            Choices ignore;
            auto& sc=a==focal ? out.scout : ignore;
            auto& pc=a==focal ? out.post : ignore;
            unsigned scout=a==focal && audit.surveyPosture>=0 ? unsigned(audit.surveyPosture) : profile;
            scan[a]=mode&1 ? choose<g::Survey>(menu,false,scout,sc,keep)
                           : choose<Control>(menu,false,profile,sc,keep);
            if (a==focal && delayed>=0) {
                // A longer survey uses two consecutive actions. Deliver the
                // result at the end of this second turn, never in advance.
                check(!postTurn);
                scan[a]=-1;
            }
            build[a]=-1;
            if (postTurn) {
                if (!(mode&2)) build[a]=choose<Control>(menu,true,profile,pc,keep);
                else if (a==focal) build[a]=choose<Focal>(menu,true,profile,pc,keep);
                else build[a]=choose<Rivals>(menu,true,profile,pc,keep);
                if (a==focal && build[a]>=0 && audit.breakTie) {
                    depth248::mark(menu,m.links,out.owned,seen);
                    build[a]=audit.breakTie(menu,profile,build[a]);
                }
                if (a==focal && build[a]>=0 && audit.openingRoute) {
                    Mask requested;
                    build[a]=audit.openingRoute(menu,profile,t+1,build[a],requested);
                    if (audit.inquiry) {
                        check(requested.none());
                        requested=audit.inquiry(menu,scout,profile,t+1,build[a],scan[a]);
                    }
                    if (requested.any() && (scan[a]>=0 || audit.permitIdleSurvey) && (!audit.extraTravel || t+1<rounds)) {
                        if (scan[a]<0) ++out.idleUsed;
                        // At most one survey per turn. Same encounter
                        // order as for nearby stars without inspecting yield.
                        check((requested & ~exits).none() && (requested & (seen|chart[a])).none());
                        for (int i=0;i<N;++i) {
                            int s=m.order[reverse ? N-1-i : i];
                            if (requested[s]) { scan[a]=s; break; }
                        }
                        check(requested[scan[a]] && owner[scan[a]]==-1);
                        ++out.remote;
                        check(!out.remoteAt[scan[a]]);
                        out.remoteAt[scan[a]]=static_cast<unsigned char>(t+1+int(audit.extraTravel));
                        if (audit.extraTravel) {
                            check(delayed<0);
                            delayed=scan[a];
                            scan[a]=-1;
                            ++out.travel;
                        }
                    }
                }
                if (audit.opening && a==focal && build[a]>=0 &&
                    (!audit.oneSystem || out.owned.count()==1))
                    build[a]=scoutPost(menu,build[a],out,audit.probe,t+1);
                if (build[a]>=0) check(chart[a][build[a]] && owner[build[a]]==-1);
                // Measurement only, after the decision and before any build.
                if (a==focal && build[a]>=0) {
                    if (audit.inspect) audit.inspect(menu,profile,build[a]);
                    Mask available;
                    for (const auto& c : menu) {
                        if (c.star==build[a]) risk=c.facts.traits&g::risky;
                        if (c.charted && (c.facts.traits&g::habitable)) available.set(c.star);
                    }
                    out.offered|=available;
                    out.opportunities+=available.any();
                    if (available.any() && !available[build[a]]) {
                        ++out.passed;
                        out.deferred|=available;
                    }
                    for (int j : m.links[build[a]]) contact|=owner[j]>=0 && owner[j]!=a;
                    check(!risk || contact);
                }
            }
        }
        // Orders use the same pre-turn snapshot. A new survey cannot pay
        // for this turn's outpost. A lost conflict still costs its action.
        if (delayed>=0 && t%2==0) {
            check(scan[focal]<0 && out.remoteAt[delayed]==t+1);
            scan[focal]=delayed;
            delayed=-1;
        }
        for (int a=0;a<P;++a) if (scan[a]>=0) {
            check(!chart[a][scan[a]]);
            chart[a].set(scan[a]);
        }
        if (scan[focal]>=0) {
            ++out.surveys;
            if (m.habitable[scan[focal]]) out.surveyHab=std::min(out.surveyHab,t+1);
        }
        for (int a=0;a<P;++a) if (build[a]>=0) {
            int site=build[a];
            const auto& priority=m.priority[t][site];
            bool wins=true,disputed=false;
            for (int b=0;b<P;++b) if (a!=b && build[b]==site) {
                disputed=true;
                if (priority[b]<priority[a]) wins=false;
            }
            if (a==focal && disputed) { ++out.conflicts; out.lost+=!wins; }
            if (!wins) continue;
            check(owner[site]==-1);
            owner[site]=a;
            if (a==focal) {
                out.owned.set(site);
                out.completed[site]=static_cast<unsigned char>(t+1);
                out.habitats+=m.habitable[site];
                if (m.habitable[site]) out.firstHab=std::min(out.firstHab,t+1);
                out.knownRisk+=risk;
                out.contactBefore+=contact;
                if (out.owned.count()==checkpoint) {
                    out.atSize=shape(m.links,out.owned);
                    out.habitats16=out.habitats;
                }
            }
        }
        // Count actual contacts only after all winners have settled. The
        // earlier count excludes simultaneous neighbours and remains separate.
        if (build[focal]>=0 && owner[build[focal]]==focal) {
            const auto& links=m.links[build[focal]];
            out.actualContact+=std::any_of(links.begin(),links.end(),
                                          [&](int j){return owner[j]>=0 && owner[j]!=focal;});
            check(out.actualContact>=out.contactBefore);
        }
        if (t+1==rounds/2) out.halfway=int(out.owned.count());
    }
    check(delayed<0 && out.travel+out.surveys<=rounds);
    check(int((out.offered&out.owned).count())==out.habitats);
    return out;
}

struct Stats {
    int runs{},matched{};
    double half{},end{},habitats{},edges{},sites{},depth{},conflicts{},lost{},distance{},swing{};
    Choices sc,pc;
    void add(const Outcome& o,bool common,double jaccard,double change) {
        ++runs;
        half+=o.halfway; end+=o.owned.count(); habitats+=o.habitats;
        conflicts+=o.conflicts; lost+=o.lost;
        distance+=jaccard; swing+=change;
        for (auto p : {std::make_pair(&sc,&o.scout),std::make_pair(&pc,&o.post)}) {
            p.first->multiple+=p.second->multiple;
            p.first->tied+=p.second->tied;
            p.first->persona+=p.second->persona;
        }
        if (common) {
            ++matched;
            edges+=o.atSize.edges; sites+=o.atSize.sites; depth+=o.atSize.depth;
        }
    }
    void print(const char* group,int arm) const {
        check(runs && matched && sc.multiple && pc.multiple);
        std::printf("%-7s %d %5d %5d %6.3f %6.3f %5.3f %6.3f %6.3f %5.3f "
                    "%6.2f %6.2f %6.2f %6.2f %6.2f %5.3f %5.3f %5.3f\n",
                    group,arm,runs,matched,half/runs,end/runs,habitats/runs,
                    edges/matched,sites/matched,depth/matched,
                    100.*sc.tied/sc.multiple,100.*pc.tied/pc.multiple,
                    100.*sc.persona/sc.multiple,100.*pc.persona/pc.multiple,
                    100*distance/runs,swing/runs,conflicts/runs,lost/runs);
    }
};
#include "growth_tradeoff.inc"
#include "growth_tradeoff.opening.inc"
#include "growth_post243.inc"
#include "growth_value247.inc"
#include "growth_depth248.inc"
#include "growth_opportunity249.inc"
#include "route250.inc"
#include "scouting.inc"
} // namespace

int main(int argc,char** argv) {
    if (argc==2 && std::string_view(argv[1])=="--scouting") return scouting::study(false);
    if (argc==2 && std::string_view(argv[1])=="--scouting-confirm") return scouting::study(true);
    if (argc==2 && std::string_view(argv[1])=="--route") return route250::study();
    if (argc==2 && std::string_view(argv[1])=="--opportunity") return opportunity249::study();
    if (argc==2 && std::string_view(argv[1])=="--opportunity-local") return opportunity249::study(true);
    if (argc==2 && std::string_view(argv[1])=="--depth") return depth248::study(false);
    if (argc==2 && std::string_view(argv[1])=="--depth-known") return depth248::study(true);
    if (argc==2 && std::string_view(argv[1])=="--value-screen") return value247::study({});
    if (argc==3 && std::string_view(argv[1])=="--value-confirm") return value247::study(argv[2]);
    if (argc==2 && std::string_view(argv[1])=="--post-screen") return postStudy({});
    if (argc==3 && std::string_view(argv[1])=="--post-confirm") return postStudy(argv[2]);
    if (argc==2 && std::string_view(argv[1])=="--opening") return opening();
    if (argc==2 && std::string_view(argv[1])=="--screen") return tradeoff({});
    if (argc==3 && std::string_view(argv[1])=="--confirm") return tradeoff(argv[2]);
    const bool allTen=argc==2 && std::string_view(argv[1])=="--all-h10";
    const bool keep=allTen || (argc==2 && std::string_view(argv[1])=="--keep-ties");
    if (argc!=1 && !keep) {
        std::puts("usage: growth_world243 [--route | --scouting | --scouting-confirm | --keep-ties | --screen | --confirm H8|H10|H12|safe|cap | --all-h10 | --opening | --post-screen | --post-confirm E1|E1.5|E2|E2C|K1.5|K2 | --value-screen | --value-confirm S2.5 | --depth | --depth-known | --opportunity | --opportunity-local]");
        return 2;
    }
    std::puts(keep ? "Ties keep control choice" : "Ties keep first maximum");
    if (allTen) std::puts("All enabled outpost rules use H10.");
    auto play=allTen ? &run<Habitat<10>,Habitat<10>> : &run<>;
    Audit audit;
    Stats totals[4],family[3][4],personality[4][4];
    int fewerEdges=0,fewerSites=0,deeper=0,fewerHabitats=0,slower=0;
    for (int kind=0;kind<3;++kind) {
        int low=N,high=0,degree=0;
        for (int seed=1;seed<=seeds;++seed) {
            auto map=generate(seed,kind);
            Stats paired[4];
            for (const auto& links : map.links) {
                low=std::min(low,int(links.size())); high=std::max(high,int(links.size()));
                degree+=int(links.size());
            }
            for (int rotation=0;rotation<P;++rotation) for (int a=0;a<P;++a) {
                Outcome pair[4][2];
                bool common=true;
                for (int arm=0;arm<4;++arm) for (int rev=0;rev<2;++rev) {
                    auto& result=pair[arm][rev];
                    result=play(map,a,rotation,arm,rev,audit,keep);
                    common &= result.owned.count()>=checkpoint;
                }
                for (int arm=0;arm<4;++arm) {
                    const auto& x=pair[arm][0].owned;
                    const auto& y=pair[arm][1].owned;
                    double distance=1.-double((x&y).count())/(x|y).count();
                    double swing=std::abs(double(x.count())-y.count());
                    for (const auto& o : pair[arm])
                        for (auto s : {&totals[arm],&family[kind][arm],&personality[(a+rotation)%P][arm],&paired[arm]})
                            s->add(o,common,distance,swing);
                }
            }
            check(paired[0].matched && paired[0].matched==paired[3].matched);
            fewerEdges+=paired[3].edges<paired[0].edges;
            fewerSites+=paired[3].sites<paired[0].sites;
            deeper+=paired[3].depth>paired[0].depth;
            fewerHabitats+=paired[3].habitats<paired[0].habitats;
            slower+=paired[3].end<paired[0].end;
        }
        std::printf("Map %d degree %d..%d mean %.3f\n",kind,low,high,double(degree)/(N*seeds));
    }
    check(audit.probes && audit.hidden && audit.unknown);
    std::printf("Invariance checks %d, hidden owners %d, uncharted candidates %d\n",
                audit.probes,audit.hidden,audit.unknown);
    std::printf("Both vs control on %d maps: fewer edges %d, fewer sites %d, deeper %d, fewer habitats %d, smaller %d\n",
                3*seeds,fewerEdges,fewerSites,deeper,fewerHabitats,slower);
    std::puts("group arm runs matched T30 T60 habitats edges16 sites16 depth16 "
              "tieS% tieP% personaS% personaP% reverse% swing contests lost");
    for (int i=0;i<4;++i) totals[i].print("all",i);
    const char* kinds[]={"sparse","dense","grouped"};
    const char* traits[]={"neutral","care","outward","setback"};
    for (int k=0;k<3;++k) for (int i=0;i<4;++i) family[k][i].print(kinds[k],i);
    for (int k=0;k<4;++k) for (int i=0;i<4;++i) personality[k][i].print(traits[k],i);
    if (allTen) return tradeoff({},true);
}
