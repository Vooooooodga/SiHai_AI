// Offline diagnostics on stdin. --diff accepts BEFORE, a single NUL, AFTER.
// Both texts must come from one authorized isolated game, without reloading.
// --before-loss allows a first frame preceding the marked wartime loss.
// Never locates archives, writes files, controls the game or feeds the mod.
#include <algorithm>
#include <array>
#include <charconv>
#include <cstdint>
#include <iostream>
#include <map>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace {
using Text = std::string_view;
using Id = std::uint32_t;
using Ids = std::set<Id>;
using Counts = std::map<Id, std::uint64_t>;
constexpr Id null_id = 4294967295U;

struct Invalid : std::runtime_error {
    using std::runtime_error::runtime_error;
};
void check(bool ok, const char* message) {
    if (!ok) throw Invalid(message);
}
bool space(char c) { return c==' ' || c=='\t' || c=='\n' || c=='\r'; }
Text unquote(Text t) {
    if (t.size()>=2 && t.front()=='"' && t.back()=='"') return t.substr(1,t.size()-2);
    return t;
}
Id number(Text t, bool nullable=false) {
    t = unquote(t);
    check(!t.empty() && t.size()<=10, "编号或数量缺失");
    Id value=0;
    auto result=std::from_chars(t.data(),t.data()+t.size(),value);
    check(result.ec==std::errc{} && result.ptr==t.data()+t.size() &&
          (nullable || value!=null_id), "编号或数量无效");
    return value;
}
Id validate_date(Text date) {
    auto dot=date.find('.');
    check(dot>=1 && dot<=6 && number(date.substr(0,dot))>0,"年份无法识别");
    auto year=number(date.substr(0,dot));
    date.remove_prefix(dot+1);
    dot=date.find('.');
    check(dot>=1 && dot<=2 && date.size()>dot+1 && date.size()<=dot+3,"日期无法识别");
    auto month=number(date.substr(0,dot)), day=number(date.substr(dot+1));
    check(month>=1 && month<=12 && day>=1 && day<=30,"日期超出游戏日历");
    return year*360+(month-1)*30+day-1;
}

// Hold views into the input. Skip quoted braces, comments and nested tables
// without tokenizing personal names or retaining their values in reports.
struct Cursor {
    Text rest;
    void skip() {
        while (!rest.empty()) {
            if (space(rest.front())) rest.remove_prefix(1);
            else if (rest.front()=='#') rest.remove_prefix(std::min(rest.size(),rest.find_first_of("\r\n")));
            else break;
        }
    }
    Text next() {
        skip();
        check(!rest.empty(), "缺少值");
        std::size_t n=0;
        if (rest.front()=='{' || rest.front()=='"') {
            int depth=0;
            bool quoted=false;
            do {
                check(n<rest.size(), "文本块或引号未结束");
                char c=rest[n++];
                if (quoted && c=='\\') {
                    check(n<rest.size(), "转义未结束");
                    ++n;
                } else if (c=='"') quoted=!quoted;
                else if (!quoted && c=='#') {
                    while (n<rest.size() && rest[n]!='\n' && rest[n]!='\r') ++n;
                } else if (!quoted && c=='{') check(++depth<=128, "层级过深");
                else if (!quoted && c=='}') --depth;
            } while (depth || quoted);
        } else {
            n=rest.find_first_of(" \t\r\n#{}=\"");
            if (n==Text::npos) n=rest.size();
            check(n>0, "无效的条目");
        }
        const auto token=rest.substr(0,n);
        rest.remove_prefix(n);
        return token;
    }
};

Text contents(Text t) {
    check(t.size()>=2 && t.front()=='{' && t.back()=='}', "未找到预期的数据块");
    return t.substr(1,t.size()-2);
}
template<class F> void each(Text entries, F visit) {
    Cursor in{entries};
    while (true) {
        in.skip();
        if (in.rest.empty()) break;
        auto key=in.next();
        in.skip();
        if (!in.rest.empty() && in.rest.front()=='=') {
            in.rest.remove_prefix(1);
            visit(unquote(key),in.next());
        } else visit(Text{},key); // lists include anonymous rows
    }
}
Text field(Text block, Text key) {
    if (block.empty()) return {};
    Text found;
    each(contents(block),[&](Text k, Text val) {
        if (k!=key) return;
        check(found.empty(),"关键字段重复");
        found=val;
    });
    return found;
}
using Rows = std::map<Id,Text>;
Rows rows(Text table) {
    Rows out;
    each(contents(table),[&](Text key,Text value) {
        check(out.size()<1000000,"表格过大");
        check(out.emplace(number(key),value).second,"重复的对象编号");
    });
    return out;
}
Text live(const Rows& table, Id id) {
    auto it=table.find(id);
    check(it!=table.end() && it->second.front()=='{',"引用对象缺失或已经消失");
    Cursor body{contents(it->second)};
    body.skip();
    check(!body.rest.empty(),"引用对象为空");
    return it->second;
}
Ids list(Text block, Text member={}, std::vector<Id>* ordered=nullptr) {
    Ids ids;
    each(contents(block),[&](Text k, Text v) {
        check(k.empty(),"无法识别列表格式");
        const Id id=number(member.empty()?v:field(v,member));
        check(ids.size()<1000000 && ids.insert(id).second,
              "列表过大或编号重复");
        if (ordered) ordered->push_back(id);
    });
    return ids;
}
bool marked(Text obj, Text flag) {
    auto v=field(field(obj,"flags"),flag);
    if (v.empty()) return false;
    check(v.front()!='{' && !unquote(v).empty() && unquote(v)!="no","标记格式或取值待核");
    return true;
}
std::optional<Id> sample(const Rows& table, Text flag) {
    std::optional<Id> id;
    for (auto [key,value] : table) {
        if (value.front()!='{' || !marked(value,flag)) continue;
        check(!id,"观察对象不唯一");
        id=key;
    }
    return id;
}

// Same 18 families as observe_fleet136.py. Keep design ids distinct even
// when different growth stages belong to the same family. No free-text
// design name or unrecognized ship_size ever reaches the report.
constexpr std::array<Text,18> families{
    "corvette","frigate","destroyer","cruiser","battleship","titan",
    "bio_titan","cosmo_crisis_destroyer","cosmo_crisis_battlecruiser",
    "cosmo_crisis_titan","cosmo_crisis_mauler","cosmo_crisis_weaver",
    "cosmo_crisis_harbinger","cosmo_crisis_stinger",
    "mauler","weaver","harbinger","stinger"
};
Text loss_family(Text country) {
    Text selected;
    const auto flags=field(country,"flags");
    each(contents(flags),[&](Text k,Text) {
        constexpr Text prefix="sh136_size_";
        if (k.substr(0,prefix.size())!=prefix) return;
        auto family=k.substr(prefix.size());
        check(selected.empty() && std::find(families.begin(),families.end(),family)!=families.end()
              && marked(country,k),"战损舰型标记重复或无法识别");
        selected=family;
    });
    check(!selected.empty(),"观察样本缺少战损舰型");
    return selected;
}
Text design_size(const Rows& designs, Id id) {
    const auto size=unquote(field(live(designs,id),"ship_size"));
    for (std::size_t i=0;i<families.size();++i) {
        auto family=families[i];
        if (i<14) {
            if (size==family) return size;
        } else if (size.substr(0,family.size())==family) {
            auto stage=size.substr(family.size());
            if (stage=="_stage_1" || stage=="_stage_2" || stage=="_stage_3") return size;
        }
    }
    throw Invalid("设计表缺少可核对的军舰舰型");
}

// Map an actual hull back to its design. Don't infer a design from its name.
Id actual_design(Text ship) {
    Text primary=field(field(ship,"ship_design_implementation"),"design");
    Text secondary=field(ship,"ship_design");
    if (!primary.empty() && !secondary.empty())
        check(number(primary)==number(secondary),"同舰设计编号冲突");
    return number(primary.empty()?secondary:primary);
}

struct Delivery {
    Id ship, design, fleet;
    Text size;
};
// The first completion may not match the loss. In that case the observer
// tracks one more hull independently, even after the first has been sunk.
struct DeliveryTrack {
    bool checked=false;
    bool built=false;
    bool same=false;
    std::optional<Delivery> hull;
};
Text family_of(Text size) {
    // design_size validated the exact family and any growth suffix.
    return size.substr(0,size.find("_stage_"));
}
std::optional<Delivery> new_hull(Text country, Id origin, const Ids& owned, const Rows& ships,
                                 const Rows& fleets, const Rows& designs, Text loss,
                                 bool later, bool recorded, bool same) {
    const auto built=sample(ships,later ? "sh139_sample_hull" : "sh136_sample_hull");
    const bool lost=marked(country,later ? "sh139_sunk" : "sh136_lost");
    const char* label=later ? "后续同类舰" : "首舰";
    if (later) {
        check(recorded || !marked(country,"sh139_returned"),"缺少后续同类舰完工记录");
        if (recorded)
            check(marked(country,"sh136_built") && !marked(country,"sh139_same"),
                  "后续舰要求首舰已交付且舰型不同");
    } else check(recorded || !same,"首舰同类标记缺少完工记录");
    if (!built) {
        check(recorded==lost,"国家完工和损失记录与舰体标记不一致");
        if (lost) std::cout << label << "已记录再损，当前没有标记舰体。\n";
        else if (!later) std::cout << "未观察到有效的新舰标记。\n";
        return std::nullopt;
    }
    check(recorded && !lost,"舰体标记与国家记录不一致");
    auto hull=live(ships,*built);
    check(!marked(hull,later ? "sh136_sample_hull" : "sh139_sample_hull"),
          "同一舰体同时标为首舰和后续舰");
    auto current=number(field(hull,"fleet"));
    check(owned.count(current) && list(field(live(fleets,current),"ships")).count(*built),
          "无法确认新舰所属国或当前舰队名册");
    const auto design=actual_design(hull);
    const auto size=design_size(designs,design);
    if (later) check(family_of(size)==loss,"后续同类舰标记与舰型不符");
    else check((family_of(size)==loss)==same,"首舰与战损同类的记录不一致");
    std::cout << label << " " << *built << "，舰型 " << size << "，当前舰队 " << current
              << (current==origin ? "，在原舰队名册中。\n" : "，本次记录中属于另一支本国舰队。\n");
    return Delivery{*built,design,current,size};
}

void composition(Text tpl, const Rows& ships, const Ids& present, const Rows& designs) {
    Counts planned, actual;
    // Public parser documentation shows this layout, but versions may differ.
    // Only summarize if all rows, counts and design ids are unambiguous.
    each(contents(field(tpl,"fleet_template_design")),[&](Text k,Text v) {
        check(k.empty(),"模板行格式未知");
        auto design=number(field(v,"design")), count=number(field(v,"count"));
        check(count<=100000 && planned.emplace(design,count).second,"模板重复或数量异常");
    });
    check(!planned.empty(),"模板没有可识别的目标数");
    for (Id id : present) ++actual[actual_design(live(ships,id))];
    std::map<Id,Text> sizes;
    std::uint64_t total=0, shortages=0, overages=0;
    for (auto [design,count] : planned) {
        total+=count;
        sizes[design]=design_size(designs,design);
    }
    check(total>0,"模板目标总数为零，没有有效编制");
    for (auto [design,count] : actual) {
        if (!sizes.count(design)) sizes[design]=design_size(designs,design);
    }
    for (auto [design,size] : sizes) {
        const auto want=planned[design], have=actual[design];
        const auto missing=want>have ? want-have : 0;
        const auto extra=have>want ? have-want : 0;
        shortages+=missing;
        overages+=extra;
        std::cout << "设计 " << design << "，舰型 " << size << "，目标 " << want
                  << "，现役 " << have << "，缺 " << missing << "，超出 " << extra << "。\n";
    }
    std::cout << "模板目标数 " << total << "，现役名册数 " << present.size()
              << "，逐设计合计缺 " << shortages << "，超出 " << overages
              << "。不同设计不抵消，尚未核减在建、在途或改装。\n";
}

// Cross-check a candidate item independently of the roster and template.
// The public 4.5.2 examples are hypotheses for 4.6.2. Even a full match
// here has no information about who submitted an order, or its destination.
Text decimal(Text t) {
    t=unquote(t);
    check(!t.empty() && t.size()<=28 && t.front()!='.' && t.back()!='.',"数值长度或格式未知");
    bool dot=false;
    for (char c : t) {
        if (c=='.' && !dot) dot=true;
        else check(c>='0' && c<='9',"未知的非负数字格式");
    }
    return t;
}
struct YardItem {
    Id design, payer;
    Text size, progress, needed;
    std::vector<std::pair<Text,Text>> amounts;
    bool numbers_readable=true;
};
YardItem read_ship_item(Text item, Id queue, Id base, const Rows& designs) {
    check(number(field(item,"queue"))==queue,"项目未回指当前船坞队列");
    std::size_t kinds=0;
    each(contents(item),[&](Text k, Text) {
        if (k.substr(0,10)=="buildable_") ++kinds;
    });
    const auto build=field(item,"buildable_ship");
    check(kinds==1 && !build.empty(),"没有唯一造舰项目类型");
    check(number(field(field(build,"orbitable"),"starbase"))==base,"项目建造地点与所属基地不符");
    const auto impl=field(build,"ship_design_implementation");
    const auto design=number(field(impl,"design"));
    auto upgrade=field(impl,"upgrade");
    check(upgrade.empty() || number(upgrade,true)==null_id,"项目可能为升级，跳过新造统计");
    check(field(build,"ship_design").empty() || number(field(build,"ship_design"))==design,
          "项目存在另一设计编号");
    YardItem result{design,number(field(item,"paying_country")),design_size(designs,design),{},{},{}};
    // Progress and cost are separate from order identity. Unknown formats
    // must neither hide a recognized ship nor be compared as zero.
    try {
        auto progress=field(item,"progress"), needed=field(item,"progress_needed");
        if (!progress.empty()) result.progress=decimal(progress);
        if (!needed.empty()) result.needed=decimal(needed);
        auto resources=field(item,"resources");
        for (Text key : {"alloys","food","minerals","energy","trade","volatile_motes",
                          "exotic_gases","rare_crystals","dark_matter","living_metal","zro"}) {
            auto v=field(resources,key);
            if (!v.empty()) result.amounts.emplace_back(key,decimal(v));
        }
    } catch (const Invalid&) {
        result.numbers_readable=false;
    }
    return result;
}

// Count the shape of the direct fields, never echo arbitrary keys or values.
// A populated block is not yet evidence of a ship order or its destination.
// Familiar field names from other tables are only hints for a future
// schema review. Do not infer that an item with "fleet" targets that fleet.
constexpr std::array<Text,6> familiar{
    "owner", "ship_design", "design", "fleet", "fleet_template", "ship_size"
};
struct Shape {
    std::size_t scalars=0, blocks=0, anonymous=0;
    std::array<Text,familiar.size()> kinds{};
};
Shape item_shape(Text item) {
    Shape result;
    each(contents(item),[&](Text key, Text value) {
        if (key.empty()) ++result.anonymous;
        else if (value.front()=='{') ++result.blocks;
        else ++result.scalars;
        for (std::size_t i=0; i<familiar.size(); ++i) {
            if (key!=familiar[i]) continue;
            auto& kind=result.kinds[i];
            if (!kind.empty()) kind="重复";
            else kind=value.front()=='{' ? "子块" : "标量";
        }
    });
    check(result.scalars || result.blocks,"项目缺少可读字段");
    return result;
}

// Keep identity and recognized fields only. All views are backed by the
// immutable text buffers, never a temporary parser or map entry. A foreign
// queue reference or a tombstone makes the ID ineligible as a "new" item.
struct Project {
    Id queue;
    std::optional<YardItem> ship;
};
struct Frame {
    Text date, loss;
    Id day=0, owner=null_id, origin=null_id, fleet_template=null_id;
    bool replacement=false;
    std::map<Id,std::pair<Id,Text>> roster; // hull -> (design, family)
    std::map<Id,std::array<Id,3>> yards;    // queue -> (base, station, station fleet)
    std::map<Id,Project> projects;
    Ids known;
    Ids known_hulls;
    DeliveryTrack first, later;
};

// A base's own build_queue can contain buildings and modules. Keep it out
// of the results but reject any alias of a selected shipyard queue.
bool shipyards(Text stations, Text construction, Id owner, const Ids& owned, const Rows& ships,
               const Rows& fleets, const Rows& designs, Text loss, Frame* frame) {
    auto bases=rows(field(stations,"starbases"));
    auto queues=rows(field(field(construction,"queue_mgr"),"queues"));
    auto items=rows(field(field(construction,"item_mgr"),"items"));
    Counts queue_refs;
    for (const auto& row : bases) {
        if (row.second.front()!='{') continue;
        for (Text key : {"shipyard_build_queue","build_queue"}) {
            auto ref=field(row.second,key);
            if (ref.empty()) continue;
            const auto qid=number(ref,true);
            if (qid!=null_id) ++queue_refs[qid];
        }
    }
    Ids seen_stations;
    std::map<Id,Id> selected;
    std::map<Id,std::vector<Id>> pending;
    Counts item_refs;
    std::size_t found=0, unknown=0, unassigned=0;
    for (auto [base,b] : bases) {
        if (b.front()!='{') continue;
        auto ref=field(b,"shipyard_build_queue");
        if (ref.empty()) continue;
        const Id qid=number(ref,true);
        if (qid==null_id) continue;
        Id station=0, sf=0;
        try {
            station=number(field(b,"station"));
            sf=number(field(live(ships,station),"fleet"));
        } catch (const Invalid&) {
            ++unassigned;
            continue;
        }
        if (!owned.count(sf)) {
            const auto q=queues.find(qid);
            if (q!=queues.end() && q->second.front()=='{') {
                auto other=field(q->second,"owner");
                check(other.empty() || number(other,true)!=owner,"本国队列所属基地无法核实");
            }
            continue;
        }
        check(seen_stations.insert(station).second,"多个基地共用同一座舰站");
        check(list(field(live(fleets,sf),"ships")).count(station),"基地舰队名册不一致");
        auto queue=live(queues,qid);
        check(number(field(queue,"owner"))==owner,"本国基地与船坞队列所有者不一致");
        check(unquote(field(queue,"type"))=="ships","未能核对造舰队列类型");
        check(queue_refs.at(qid)==1,"船坞队列被其他基地或建设队列引用");
        ++found;
        auto entries=field(queue,"items");
        if (entries.empty()) {
            ++unknown;
            continue;
        }
        selected.emplace(qid,base);
        if (frame) frame->yards.emplace(qid,std::array<Id,3>{base,station,sf});
        auto& order=pending[qid];
        list(entries,{},&order);
        for (Id item : order)
            check(item_refs.emplace(item,0).second,"多个本国队列引用同一个项目");
    }
    // Also check other documented queue lists, including other empires.
    // Never use these foreign entries as input to a strategic decision.
    if (frame) for (const auto& entry : items) frame->known.insert(entry.first);
    if (frame || !item_refs.empty()) {
        for (const auto& row : queues) {
            if (row.second.front()!='{') continue;
            if (frame && unquote(field(row.second,"type"))=="ships") {
                auto who=field(row.second,"owner");
                if (!who.empty() && number(who,true)==owner)
                    check(selected.count(row.first),"本国存在未归入已核对基地的造舰队列，停止差分");
            }
            auto entries=field(row.second,"items");
            if (entries.empty()) continue;
            each(contents(entries),[&](Text k, Text v) {
                check(k.empty(),"队列项目列表格式未知");
                auto id=number(v);
                if (frame) {
                    frame->known.insert(id);
                    check(frame->known.size()<=1000000,"项目索引过大");
                }
                auto it=item_refs.find(id);
                if (it!=item_refs.end()) ++it->second;
            });
        }
    }
    std::size_t eligible=0, same=0, foreign=0, unclear=0;
    for (const auto& [qid,order] : pending) {
        const auto queue=live(queues,qid);
        auto disabled=unquote(field(queue,"disabled"));
        std::cout << "基地 " << selected.at(qid) << "，船坞队列 " << qid
                  << "，原列表项目数 " << order.size()
                  << (disabled=="yes" ? "，停用" : disabled=="no" ? "，未停用" : "，启用情况未知")
                  << "。\n";
        std::size_t position=0;
        for (Id id : order) {
            check(item_refs.at(id)==1,"项目在队列中的位置不唯一");
            const auto raw=live(items,id);
            if (frame) frame->projects.emplace(id,Project{qid,std::nullopt});
            std::cout << "  序位 " << ++position << "，项目 " << id;
            try {
                const auto item=read_ship_item(raw,qid,selected.at(qid),designs);
                if (frame) frame->projects.at(id).ship=item;
                std::cout << "，候选设计 " << item.design << "，舰型 " << item.size
                          << "，记录付款国 " << item.payer;
                if (item.payer==owner) {
                    ++eligible;
                    if (!loss.empty() && family_of(item.size)==loss) {
                        ++same;
                        std::cout << "，与战损同类";
                    }
                } else {
                    ++foreign;
                    std::cout << "，付款国不同，不计入本国";
                }
                if (item.numbers_readable) {
                    std::cout << "，进度 " << (item.progress.empty() ? Text("?") : item.progress)
                              << "/" << (item.needed.empty() ? Text("?") : item.needed);
                    for (const auto& [key,value] : item.amounts) std::cout << "，" << key << "=" << value;
                    if (item.amounts.empty()) std::cout << "，资源项未知";
                } else std::cout << "，进度或资源格式待核，不作数值比较";
                std::cout << "。\n";
                continue;
            } catch (const Invalid& e) {
                ++unclear;
                std::cout << "，" << e.what();
            }
            auto shape=item_shape(raw);
            std::cout << "，标量字段 " << shape.scalars
                      << "，子块 " << shape.blocks << "，匿名项 " << shape.anonymous;
            for (std::size_t i=0; i<familiar.size(); ++i) {
                if (!shape.kinds[i].empty()) std::cout << "，" << familiar[i] << "（" << shape.kinds[i] << "）";
            }
            std::cout << "。类型和目标未核实。\n";
        }
    }
    if (!item_refs.empty()) {
        std::cout << "已列队列中，符合旧版结构且本国付款的候选军舰 " << eligible;
        if (!loss.empty()) std::cout << "，其中与战损同类 " << same;
        std::cout << "，其他付款国 " << foreign << "，未分类 " << unclear
                  << "。项目可早于战损，资源记录不证明扣款，未确认目标舰队。\n";
    }
    // Other incomplete queues must not hide any readable entries above.
    check(!unassigned, "存在无法确认归属的基地，已排除");
    check(found>0 && unknown==0, "未找到本国可核对的船坞或部分队列缺少项目表");
    // Nonempty lists have no validated item schema yet. A readable list
    // does not make these projects confirmed orders.
    return item_refs.empty();
}

bool audit(Text data, std::optional<std::pair<Id,Id>> pair, Frame* frame=nullptr) {
    std::map<Text,Text> sections;
    each(data,[&](Text k,Text v) {
        if (k=="country" || k=="fleet" || k=="ships" || k=="fleet_template" || k=="ship_design" ||
            k=="version" || k=="date" || k=="starbase_mgr" || k=="construction")
            check(sections.emplace(k,v).second,"顶层字段重复");
    });
    auto version=unquote(sections["version"]), date=unquote(sections["date"]);
    auto split=version.find_last_of(" ");
    if (split!=Text::npos) version.remove_prefix(split+1);
    check(version=="v4.6.2" || version=="4.6.2","仅接受能识别的 4.6.2 文本");
    auto day=validate_date(date);
    auto countries=rows(sections["country"]), fleets=rows(sections["fleet"]), ships=rows(sections["ships"]);
    Id owner, origin;
    Text lost;
    if (pair) {
        owner=pair->first;
        origin=pair->second;
        if (frame) {
            check(!sample(countries,"sh136_sample_owner") && !sample(fleets,"sh136_sample_origin"),
                  "战损前基线已含观察对象，请核对样本");
            std::cout << "战损前基线，按后一份的国家与舰队编号回查。\n";
        } else std::cout << "手工指定对象，仅核对结构。取样时与当前的 AI 身份均未知，无法证明损舰或观察期。\n";
    } else {
        auto c=sample(countries,"sh136_sample_owner"), f=sample(fleets,"sh136_sample_origin");
        check(c && f,"缺少本案国家或原舰队标记");
        owner=*c;
        origin=*f;
    }
    // .1 binds the pair at the loss. .9 rechecks the original fleet
    // after a postwar choice. Neither proves current control.
    if (!pair || frame) {
        auto source=live(countries,owner);
        check(!marked(source,"sh136_sample_closed"),"该案已结束");
        check(marked(source,"sh_start") && marked(source,"sh_campaign_028") &&
              !marked(source,"sihai_l3_initial_ai") && !marked(source,"sihai_l4_initial") &&
              !marked(source,"sh_retired"),"无法核对观察国四海登记");
        if (!pair) {
            lost=loss_family(source);
            bool replacement=marked(source,"sh138_sample_replacement");
            if (frame) frame->replacement=replacement;
            std::cout << (replacement ? "战后选择补造时取样。" : "战损时取样。")
                      << "取样时符合四海常规 AI 战损标记，损失舰型 " << lost
                      << "。当前 AI 身份、控制权及实际观察时长未知。\n";
        }
    }
    auto country=live(countries,owner), fleet=live(fleets,origin);
    auto owned=list(field(field(country,"fleets_manager"),"owned_fleets"),"fleet");
    check(owned.count(origin),"目标舰队不属于该国");
    for (auto [other,record] : countries) {
        if (other==owner || record.front()!='{') continue;
        auto other_owned=field(field(record,"fleets_manager"),"owned_fleets");
        if (other_owned.empty()) continue;
        for (Id fleet_id : list(other_owned,"fleet"))
            check(!owned.count(fleet_id),"本国舰队也出现在其他国家的持有列表中");
    }
    auto present=list(field(fleet,"ships"));
    check(!present.empty(),"原舰队名册为空");
    for (Id id : present)
        check(number(field(live(ships,id),"fleet"))==origin,"名册与实舰不一致");
    std::cout << "游戏日期 " << date << "，国家 " << owner << "，舰队 " << origin
              << "，可双向核对的现役舰船 " << present.size() << "。\n";
    bool complete=true;
    Rows designs;
    try {
        designs=rows(sections["ship_design"]);
        check(!designs.empty(),"设计表为空");
    } catch (const Invalid& e) {
        if (frame) throw;
        complete=false;
        std::cout << "设计表不可核实。" << e.what() << "。\n";
    }
    if (frame) {
        // Include other fleets and tombstones. A transfer from another
        // fleet or a reused id cannot be counted as a newly seen ship.
        for (const auto& row: ships) frame->known_hulls.insert(row.first);
    }
    if (!pair) {
        for (bool later : {false,true}) {
            try {
                const bool built=marked(country,later ? "sh139_later" : "sh136_built");
                const bool same=later ? built : marked(country,"sh139_same");
                auto hull=new_hull(country,origin,owned,ships,fleets,designs,lost,later,built,same);
                if (frame) (later ? frame->later : frame->first)=DeliveryTrack{true,built,same,hull};
            } catch (const Invalid& e) {
                complete=false;
                std::cout << (later ? "后续同类舰" : "首舰") << "去向待核。" << e.what() << "。\n";
            }
        }
    }
    try {
        auto tid=number(field(fleet,"fleet_template"));
        auto templates=rows(sections["fleet_template"]);
        auto tpl=live(templates,tid);
        check(number(field(tpl,"fleet"))==origin &&
              list(field(field(country,"fleet_template_manager"),"fleet_template")).count(tid),
              "舰队与国家的模板编号不一致");
        std::cout << "三方一致的模板编号 " << tid << "。\n";
        if (frame) {
            frame->day=day;
            frame->date=date;
            frame->owner=owner;
            frame->origin=origin;
            frame->loss=lost;
            frame->fleet_template=tid;
            for (Id id : present) {
                auto design=actual_design(live(ships,id));
                frame->roster.emplace(id,std::make_pair(design,family_of(design_size(designs,design))));
            }
        }
        // Target counts are an unverified schema. A missing count prevents
        // a deficit estimate, but does not invalidate a verified template
        // link, roster or shipyard project identity.
        try {
            composition(tpl,ships,present,designs);
        } catch (const Invalid& e) {
            complete=false;
            std::cout << "模板编制未知。" << e.what() << "。不推算缺额。\n";
        }
    } catch (const Invalid& e) {
        if (frame) throw;
        complete=false;
        std::cout << "模板编制未知。" << e.what() << "。\n";
    }
    try {
        if (!shipyards(sections["starbase_mgr"],sections["construction"],owner,owned,ships,fleets,designs,lost,frame)) {
            complete=false;
            std::cout << "非空队列使用 4.5.2 的字段假设，4.6.2 实际含义待验证。\n";
        }
    } catch (const Invalid& e) {
        if (frame) throw;
        complete=false;
        std::cout << "船坞记录不完整。" << e.what() << "。\n";
    }
    std::cout << (complete ? "所查结构可读。" : "所查记录仅有部分证据。")
              << "无法判断在途舰船、付费或应补数量。此报告不授权发令。\n";
    return complete && (!pair || frame);
}

// Compare non-negative decimal fields without rounding a large game value.
// Missing progress cannot be compared. It never means zero progress.
bool progress_fell(Text before, Text after) {
    if (before.empty() || after.empty()) return false;
    auto parts=[](Text v) {
        auto dot=v.find('.');
        auto whole=v.substr(0,dot);
        auto fraction=dot==Text::npos ? Text{} : v.substr(dot+1);
        while (!whole.empty() && whole.front()=='0') whole.remove_prefix(1);
        while (!fraction.empty() && fraction.back()=='0') fraction.remove_suffix(1);
        return std::make_pair(whole,fraction);
    };
    auto a=parts(before), b=parts(after);
    if (a.first.size()!=b.first.size()) return a.first.size()>b.first.size();
    return a>b;
}

// A finishing project and a matching new hull have no demonstrated shared
// identifier. Report the intersection; never assign a project to the hull.
void inspect_delivery(const Frame& a, const Frame& b, bool before_loss, bool later) {
    const auto& previous=later ? a.later : a.first;
    const auto& current=later ? b.later : b.first;
    if (!current.checked || !current.hull) return;
    const auto& hull=*current.hull;
    const char* label=later ? "后续同类舰" : "首舰";
    if (before_loss) {
        std::cout << "前份早于战损，不能把既有项目归于战损后的补造。\n";
        return;
    }
    // A known first delivery of another class does not exclude a new
    // same-family delivery. Do reject conflicting or unreadable first marks.
    if (!previous.checked || previous.built || a.known_hulls.count(hull.ship) ||
        (later && (!a.first.checked || !b.first.checked || a.first.same || b.first.same ||
                   (a.first.built && b.first.hull &&
                    (!a.first.hull || a.first.hull->ship!=b.first.hull->ship))))) {
        std::cout << label << "的前后记录存疑、此前已交付或舰体编号已出现，排除新交付对照。\n";
        return;
    }
    if (family_of(hull.size)!=b.loss) {
        std::cout << "新见首舰与损失舰种不同，不关联补舰项目。\n";
        return;
    }
    std::size_t compatible=0;
    for (const auto& [id,project]:a.projects) {
        if (b.known.count(id) || !project.ship) continue;
        const auto& order=*project.ship;
        if (order.payer!=b.owner || order.design!=hull.design || order.size!=hull.size) continue;
        const auto site=b.yards.find(project.queue);
        if (site==b.yards.end() || site->second!=a.yards.at(project.queue)) continue;
        ++compatible;
    }
    std::cout << "新见" << label << " " << hull.ship << "，设计 " << hull.design
              << (hull.fleet==b.origin ? "，已在原队名册。" : "，未在原队名册。")
              << "此前存在、后份消失且船坞归属未变的本国同设计同舰型项目 " << compatible
              << " 项。即使只有一项，也不能排除取消或期间另行建造。\n";
}

// Do not join by queue position, player-chosen text, estimated price or size.
// Queue IDs can survive base reassignment. Item IDs can be reused. Neither
// matching endpoints nor a missing project prove a continuous order history.
bool compare(Text before, Text after, bool baseline) {
    Frame first, last;
    std::cout << "后一份状态核对，要求有效观察标记。\n";
    bool complete=audit(after,std::nullopt,&last);
    check(!baseline || !last.replacement,"战损前基线不能与战后补造样本比较");
    std::cout << "前一份状态核对。\n";
    std::optional<std::pair<Id,Id>> selected;
    if (baseline) selected=std::make_pair(last.owner,last.origin);
    if (!audit(before,selected,&first)) complete=false;
    check(first.day<last.day && last.day-first.day<=180,"两份日期必须递增且间隔不超过 180 天");
    check(first.owner==last.owner && first.origin==last.origin &&
          first.fleet_template==last.fleet_template,"两份的国家、原舰队或模板编号不符");
    check(baseline || (first.loss==last.loss && first.replacement==last.replacement),
          "战损舰型或取样阶段不一致");
    std::size_t shared=0, missing=0;
    for (const auto& [id,hull] : first.roster) {
        auto it=last.roster.find(id);
        if (it==last.roster.end()) missing+=hull.second==last.loss;
        else if (it->second==hull) ++shared;
    }
    check(shared>0,"未能验证至少一艘同编号同设计的原舰仍在队");
    check(!baseline || missing>0,"基线中未见同类舰离开原舰队名册，无法绑定战损前后");
    std::size_t common=0;
    for (const auto& [id,site] : last.yards) {
        auto it=first.yards.find(id);
        if (it!=first.yards.end() && it->second==site) ++common;
    }
    check(common>0,"两份未见同编号且基地、舰站、舰站所属舰队一致的船坞队列");
    if (common!=first.yards.size() || common!=last.yards.size()) complete=false;
    std::cout << "差分 " << first.date << " 至 " << last.date << "，相隔 " << last.day-first.day
              << " 天。国家 " << last.owner << "，原舰队 " << last.origin
              << "，模板 " << last.fleet_template << "，同编号同设计在队舰船 " << shared
              << "，原队名册不再出现的同类舰 " << missing << "。离队原因未知。\n"
              << "本国船坞队列，前 " << first.yards.size() << "，后 " << last.yards.size()
              << "，两次归属一致 " << common << "。必须另行确认同一战局且未读档。\n";

    std::size_t retained=0, changed=0, left=0, skipped=0, foreign=0, added=0, same=0;
    for (const auto& [id,prior] : first.projects) {
        if (last.projects.count(id)) continue;
        std::cout << "项目 " << id << " 原属队列 " << prior.queue;
        if (last.known.count(id)) {
            ++skipped;
            std::cout << "，已离开本国已核队列，其他记录仍有同编号，去向不明。\n";
        } else {
            ++left;
            std::cout << "，后份不再出现。无法区分完工、取消与其他变化。\n";
        }
    }
    for (const auto& [id,now] : last.projects) {
        std::cout << "项目 " << id << "，后份队列 " << now.queue;
        if (now.ship && now.ship->payer!=last.owner) {
            ++foreign;
            std::cout << "，付款国 " << now.ship->payer << " 与本国不符";
        }
        auto old=first.projects.find(id);
        auto site=first.yards.find(now.queue);
        bool same_yard=site!=first.yards.end() && site->second==last.yards.at(now.queue);
        if (old!=first.projects.end()) {
            const auto& prev=old->second;
            if (!same_yard || prev.queue!=now.queue) {
                ++changed;
                std::cout << "，同编号的队列或基地改变，原队列 " << prev.queue << "，排除。\n";
            } else if (!now.ship || !prev.ship) {
                ++skipped;
                std::cout << "，至少一份类型不明，不能识别为新造。\n";
            } else {
                const auto& a=*prev.ship;
                const auto& b=*now.ship;
                if (a.design!=b.design || a.size!=b.size || a.payer!=b.payer) {
                    ++changed;
                    std::cout << "，同编号异项，设计 " << a.design << " → " << b.design
                              << "，舰型 " << a.size << " → " << b.size
                              << "，付款国 " << a.payer << " → " << b.payer << "，排除。\n";
                } else if (!a.numbers_readable || !b.numbers_readable) {
                    ++skipped;
                    std::cout << "，前份已有此编号，进度或资源无法比较，排除新增。\n";
                } else if (a.amounts!=b.amounts || a.needed!=b.needed || progress_fell(a.progress,b.progress)) {
                    ++skipped;
                    std::cout << "，同编号资源记录或所需进度改变，或当前进度下降，连续性待核。\n";
                } else {
                    ++retained;
                    std::cout << "，前份已有同编号、地点、设计、舰型和付款国，排除新增。\n";
                }
            }
        } else if (first.known.count(id)) {
            ++skipped;
            std::cout << "，前份项目表或其他队列已有此编号，排除新增。\n";
        } else if (!same_yard || !now.ship || now.ship->payer!=last.owner) {
            ++skipped;
            std::cout << "，缺少同一船坞、可识别军舰或本国付款字段，跳过。\n";
        } else {
            ++added;
            bool match=family_of(now.ship->size)==last.loss;
            same+=match;
            std::cout << "，新增候选，设计 " << now.ship->design << "，舰型 " << now.ship->size
                      << (match ? "，与战损同类。\n" : "，与战损不同类。\n");
        }
    }
    inspect_delivery(first,last,baseline,false);
    inspect_delivery(first,last,baseline,true);
    std::cout << "两次记录相符 " << retained << "，同编号异项或换队列 " << changed
              << "，后份不见 " << left << "，跳过 " << skipped << "，新增候选 " << added
              << "，其中与战损同类 " << same << "。后份付款国不符共 " << foreign << "，不另加。\n"
              << "仅比较两个时刻。其间出现又消失的项目不可见。同类项目不一定补入原舰队。"
              << "无法确认下单时间、下单者、实际扣费或某订单的交付去向。仍需核对 4.6.2 的队列字段。\n";
    return complete;
}
} // namespace

int main(int argc, char** argv) {
    bool diff=argc>=2 && Text(argv[1])=="--diff";
    bool baseline=diff && argc==3 && Text(argv[2])=="--before-loss";
    if (!(argc==1 || (argc==4 && Text(argv[1])=="--pair") || (diff && argc==2) || baseline)) {
        std::cerr << "sihai-fleet-state [--pair COUNTRY_ID FLEET_ID] < gamestate\n"
                  << "sihai-fleet-state --diff [--before-loss] < BEFORE_NUL_AFTER\n";
        return 64;
    }
    try {
        std::optional<std::pair<Id,Id>> pair;
        if (argc==4) pair=std::make_pair(number(argv[2]),number(argv[3]));
        std::ios::sync_with_stdio(false);
        std::cin.tie(nullptr);
        std::string input, before;
        bool split=false;
        std::array<char,65536> buf{};
        while (std::cin.read(buf.data(),buf.size()) || std::cin.gcount()) {
            Text data(buf.data(),static_cast<std::size_t>(std::cin.gcount()));
            auto pos=data.find('\0');
            if (pos!=Text::npos) {
                check(diff && !split,"文本包含意外的 NUL 字节");
                check(input.size()+pos<=256u*1024*1024,"前份文本超过 256 MiB");
                input.append(data.data(),pos);
                before.swap(input);
                split=true;
                data.remove_prefix(pos+1);
                check(data.find('\0')==Text::npos,"差分输入只能包含一个 NUL 分隔符");
            }
            check(input.size()+data.size()<=256u*1024*1024,"文本超过 256 MiB");
            input.append(data.data(),data.size());
        }
        check(!std::cin.bad() && std::cin.eof(),"只接受完整的游戏状态纯文本");
        if (diff) {
            check(split && !before.empty() && !input.empty(),"差分需要前后两份纯文本，中间用一个 NUL 字节分隔");
            return compare(before,input,baseline) ? 0 : 3;
        }
        return audit(input,pair) ? 0 : 3;
    } catch (const Invalid& e) {
        std::cerr << "停止核对。" << e.what() << "。\n";
        return 2;
    }
}
