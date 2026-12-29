// Fresh, paired H10-only early expansion experiment, seeds 33..64.
// The 96 observations sharing a seed stay together for uncertainty estimates.
struct OpeningStats {
    enum {Survey,Wait,Win10,Win20,Win60,Held,Size,Edges,Border,Depth,Contacts,Count};
    double total[Count]{};
    int runs{},matched{};
    void add(const Outcome& o,bool match) {
        ++runs;
        total[Survey]+=std::min(o.surveyHab,rounds);
        total[Wait]+=std::min(o.firstHab,rounds);
        total[Win10]+=100*(o.firstHab<=10);
        total[Win20]+=100*(o.firstHab<=20);
        total[Win60]+=100*(o.firstHab<=rounds);
        total[Held]+=o.habitats;
        total[Size]+=o.owned.count();
        total[Contacts]+=o.actualContact;
        if (match) {
            ++matched;
            total[Edges]+=o.atSize.edges;
            total[Border]+=o.atSize.sites;
            total[Depth]+=o.atSize.depth;
        }
    }
    double avg(int k) const {
        int n=k>=Edges && k<=Depth ? matched : runs;
        check(n>0);
        return total[k]/n;
    }
};

void openingPair(bool wide,bool delay,bool oneSystem) {
    using S=OpeningStats;
    double sum[S::Count]{},square[S::Count]{};
    S all[2];
    Audit audit[2];
    for (int x=0;x<2;++x) {
        auto& a=audit[x];
        a.opening=true; a.probe=x; a.wide=wide; a.delay=delay; a.oneSystem=oneSystem;
    }
    int options=0,changes=0,faster=0,slower=0;
    for (int seed=33;seed<=64;++seed) {
        S block[2];
        for (int kind=0;kind<3;++kind) {
            auto m=generate(seed,kind);
            for (int rotation=0;rotation<P;++rotation) for (int seat=0;seat<P;++seat)
            for (bool reverse:{false,true}) {
                Outcome o[2];
                for (int x=0;x<2;++x)
                    o[x]=run<Habitat<10>,Habitat<10>>(m,seat,rotation,3,reverse,audit[x],true);
                auto& a=o[0]; auto& b=o[1];
                check(a.options==b.options && a.reroute==b.reroute &&
                      a.old==b.old && a.replacement==b.replacement);
                options+=a.options;
                if (a.reroute) {
                    check(wide && a.old!=a.replacement);
                    ++changes;
                    faster+=b.firstHab<a.firstHab;
                    slower+=b.firstHab>a.firstHab;
                } else check(a.owned==b.owned && a.firstHab==b.firstHab && a.surveyHab==b.surveyHab);
                bool match=a.owned.count()>=checkpoint && b.owned.count()>=checkpoint;
                for (int x=0;x<2;++x) {
                    block[x].add(o[x],match);
                    all[x].add(o[x],match);
                }
            }
        }
        for (int k=0;k<S::Count;++k) {
            double d=block[1].avg(k)-block[0].avg(k);
            sum[k]+=d; square[k]+=d*d;
        }
    }
    if (oneSystem && !delay) check(!options);
    check(audit[0].probes==all[0].runs*rounds && audit[1].probes==all[1].runs*rounds);
    std::printf("exits=%d delay=%d homeOnly=%d runs=%d match=%d options=%d changes=%d faster=%d equal=%d slower=%d\n",
                wide,delay,oneSystem,all[0].runs,all[0].matched,options,changes,faster,changes-faster-slower,slower);
    constexpr const char* labels[]={"survey","wait","%<=10","%<=20","%<=60","habitat","size","edges16","border16","depth16","contacts"};
    static_assert(std::size(labels)==S::Count);
    std::puts("metric        H10    probe    blockD     95% lower/upper");
    for (int k=0;k<S::Count;++k) {
        constexpr int n=32;
        double d=sum[k]/n;
        double hw=2.04*std::sqrt(std::max(0.,square[k]-n*d*d)/(n*(n-1)));
        std::printf("%-9s %8.4f %8.4f %+8.4f [%+8.4f,%+8.4f]\n",
                    labels[k],all[0].avg(k),all[1].avg(k),d,d-hw,d+hw);
    }
}

int opening() {
    std::puts("H10, seeds 33..64, one diversion before first habitable acquisition");
    for (bool wide:{false,true}) {
        openingPair(wide,false,true);
        openingPair(wide,true,true);
        openingPair(wide,false,false);
    }
    return 0;
}
