// Standalone reader of actual Stellaris effect records, never a game command sender.
// ./sihai-fleet < /path/to/isolated/user/logs/game.log
// During a live run --stream also prints transitions as complete lines arrive.
#include <array>
#include <charconv>
#include <cstdint>
#include <iostream>
#include <string_view>

namespace {
using Text = std::string_view;
using Count = std::uint64_t;

bool take(Text& s, Text prefix) {
    if (s.substr(0, prefix.size()) != prefix) return false;
    s.remove_prefix(prefix.size());
    return true;
}

bool number(Text& s, char delimiter, int& out) {
    const auto end = s.find(delimiter);
    if (end == 0 || end == Text::npos || end > 9 || s.front() == '-') return false;
    const auto parsed = std::from_chars(s.data(), s.data()+end, out);
    if (parsed.ec != std::errc{} || parsed.ptr != s.data()+end) return false;
    s.remove_prefix(end+1);
    return true;
}

struct Record {
    Text day, file, message;
    int serial = 0;
    Count line_number = 0;
};

// The game date, event source and message must be from the same log envelope.
// Never split on country, fleet or ship names. They are neither unique nor stable.
bool parse(Text s, Record& r) {
    if (!s.empty() && s.back() == '\r') s.remove_suffix(1);
    if (s.empty() || s.front() != '[') return false;
    auto clock = s.find(']');
    if (clock == Text::npos || clock > 18) return false;
    s.remove_prefix(clock+1);
    int code = 0, year = 0, month = 0, day = 0, line = 0;
    if (!take(s,"[effect_impl.cpp:") || !number(s,']',code) || !take(s,": [")) return false;
    auto end = s.find(']');
    if (end == Text::npos || end > 14) return false;
    r.day = s.substr(0,end);
    if (!number(s,'.',year) || !number(s,'.',month) || !number(s,']',day)
        || year < 1 || year > 999999 || month < 1 || month > 12 || day < 1 || day > 30
        || !take(s," Log effect, ")) return false;
    r.serial = year*360 + (month-1)*30 + day-1;
    // Direct events and the one documented nested cleanup callback have
    // different source envelopes. Ignore unrelated scripted effects.
    const bool cleanup=take(s,"common/scripted_effects/sihai_refit.txt:");
    if (cleanup) {
        if (!number(s,' ',line) || !take(s,"@ scripted effect sh_refit139_interrupt at ")) return true;
        auto outer=s.find("file: events/");
        if (outer==Text::npos || s.find(". ")<outer) return false;
        s.remove_prefix(outer);
    }
    if (!take(s,"file: events/")) return true; // date only, no evidence of delivery
    end = s.find(" line: ");
    if (end == Text::npos) return false;
    r.file = cleanup ? Text("sh_refit139_interrupt") : s.substr(0,end);
    s.remove_prefix(end+7);
    if (!number(s,'.',line) || !take(s," ")) return false;
    r.message = s;
    return true;
}

// Only parse the fixed fields emitted by the isolated observer. Numeric
// formatting varies by locale, so never coerce ambiguous values to zero.
bool numeric(Text field) {
    if (field.empty() || field.size()>24) return false;
    if (field.front()=='-' || field.front()=='+') field.remove_prefix(1);
    if (field.empty() || field.front()=='.' || field.back()=='.') return false;
    bool decimal=false;
    for (char c : field) {
        if (c=='.' && !decimal) decimal=true;
        else if (c<'0' || c>'9') return false;
    }
    return true;
}

using Snapshot = std::array<Text,9>;
bool snapshot(Text row, Snapshot& values) {
    constexpr Snapshot fields={"a=","f=","sa=","sf=","ua=","uf=","cap=","yards=","n="};
    for (std::size_t i=0;i<fields.size();++i) {
        if (!take(row,fields[i])) return false;
        auto end=row.find(' ');
        if ((end==Text::npos)!=(i+1==fields.size())) return false;
        values[i]=row.substr(0,end);
        if (!numeric(values[i])) return false;
        if (end!=Text::npos) row.remove_prefix(end+1);
    }
    return true;
}

struct Case {
    int opened = 0, built = 0, invalid = 0;
    bool joined = false, fought = false, lost = false;
    bool same_class = false, together = false;
    bool merging = false, replacement = false;
    bool later = false, returned = false, sunk = false;
    bool end_seen = false, verified = false;
    unsigned readings = 0, usable = 0;
};

// The game formats flag readbacks as numbers. Only exact booleans, with
// optional zero fractional digits, can corroborate the event stream.
using Flags = std::array<bool,9>;
bool flags(Text row, Flags& out) {
    constexpr std::array<Text,9> keys={"built=","same=","joined=","fought=","together=",
                                       "lost=","later=","returned=","sunk="};
    for (std::size_t i=0;i<keys.size();++i) {
        if (!take(row,keys[i]) || row.empty() || (row.front()!='0' && row.front()!='1')) return false;
        out[i]=row.front()=='1';
        row.remove_prefix(1);
        if (take(row,".") || take(row,",")) {
            if (!take(row,"0")) return false;
            while (take(row,"0")) {}
        }
        if (i+1<keys.size() && !take(row," ")) return false;
    }
    return row.empty();
}

// These records are per-country attempts, independent of the single
// galaxy-wide 180-day sample. The same hull may appear in both. The
// callbacks have no shared public ID, so never join by date or name.
struct JoinRecords {
    enum Stage { delivery, already, unavailable, incompatible, request, order, returned, unconfirmed, stages };
    static constexpr std::array<Text,stages> names={
        "delivery","already","unavailable","incompatible","request","order","returned","unconfirmed"};
    std::array<Count,stages> counts{};
    Count rejected = 0;

    void read(const Record& r, Text s, bool stream) {
        const auto word=s.substr(0,s.find(' '));
        std::size_t i=0;
        while (i<stages && word!=names[i]) ++i;
        s.remove_prefix(word.size());
        if (i==stages || r.file!=(i==order?"sihai_fleet136.txt":"sihai_refit.txt") ||
            !take(s," country=") || s.empty()) {
            ++rejected;
            return;
        }
        ++counts[i];
        // The original line retains the country and hull or fleet names.
        // Avoid printing uncontrolled in-game text to the terminal.
        if (stream) std::cout << r.day << " JOIN " << word << " 输入第 " << r.line_number << " 行" << std::endl;
    }

    void report(bool resumed) const {
        bool any=false;
        for (auto n:counts) any|=n!=0;
        if (!any && !rejected) return;
        std::cout << "逐国合编记录　交付 " << counts[delivery] << "，请求前已归队 " << counts[already]
                  << "，对象或时机不符 " << counts[unavailable] << "，合编条件不符 " << counts[incompatible]
                  << "，进入请求分支 " << counts[request] << "，观察到合并令 " << counts[order]
                  << "，30 天后在原舰队 " << counts[returned] << "，复查未确认 " << counts[unconfirmed] << "。\n"
                  << "各步独立计数。请求记录在发令前写入，合并令只在隔离版观察且不含目标。归队可能来自原版。"
                  << "与 180 天样本可能重复，不合计。\n";
        if (resumed) std::cout << "读档后的合编事件可能来自读档前的请求。\n";
        if (rejected) std::cout << "合编记录来源或格式不符，排除 " << rejected << " 条。\n";
    }
};

struct Run {
    int started = 0, last = 0, ready = 0, previous_open = 0;
    bool resumed = false, broken = false;
    Count losses = 0, wartime = 0, before = 0, priority = 0, upgrades = 0;
    Count handoff = 0, late = 0, choices = 0, partial_deliveries = 0;
    Count cancelled = 0, scheduled = 0, admitted = 0, exhausted = 0, interrupted = 0;
    Count day_choices = 0, day_replies = 0, unanswered = 0, unmatched = 0;
    Count opened = 0, closed = 0, invalid = 0, stale = 0, incomplete = 0;
    Count built = 0, same_class = 0, joined = 0, fought = 0, together = 0;
    Count first90 = 0, first90_same = 0, lost = 0, lost_after_join = 0;
    Count same_joined = 0, same_together = 0;
    Count merging = 0, merged_after = 0;
    Count refits = 0, busy = 0, no_origin = 0, refit_built = 0, refit_same = 0;
    Count refit_joined = 0, refit_together = 0, refit_within = 0, refit_lost = 0;
    Count partial = 0, paired = 0, triples = 0, unknowns = 0, missing_origin = 0;
    Count later = 0, returned = 0, sunk = 0, refit_later = 0, refit_returned = 0, refit_sunk = 0;
    Count verified = 0, absent = 0, unreadable = 0, conflicts = 0;
    bool navy = false, tracking = false;
    Case active;
    JoinRecords joins;

    // .9 runs immediately after a replacement choice. A reply on another
    // date cannot fill a missing one. Equal totals don't prove identity.
    void finish_day() {
        if (navy) {
            if (day_choices>day_replies) unanswered+=day_choices-day_replies;
            else unmatched+=day_replies-day_choices;
        }
        day_choices=day_replies=0;
    }

    void track(const Record& r, Text s, bool stream) {
        if (r.file=="sihai_start.txt" && s=="ready") {
            if (!navy || tracking || r.serial!=started || opened) broken=true;
            tracking=true;
            return;
        }
        if (r.file!="sihai_fleet136.txt") return;
        if (!tracking) { broken=true; return; }
        if (resumed && !opened && r.serial-started<=180) { ++stale; return; }
        if (!active.opened || r.serial-active.opened>180 || active.end_seen) { broken=true; return; }
        if (take(s,"end ")) {
            if (active.invalid ? r.serial!=active.invalid : r.serial-active.opened!=180) broken=true;
            active.end_seen=true;
            Flags observed{};
            const Flags expected={active.built!=0,active.same_class,active.joined,active.fought,
                                  active.together,active.lost,active.later,active.returned,active.sunk};
            if (active.invalid && s=="unavailable") return;
            if (!flags(s,observed)) ++unreadable;
            else if (observed!=expected) ++conflicts;
            else active.verified=true;
            return;
        }
        // A different first hull can be lost before the first matching one
        // arrives. Neither its loss nor its joining the fleet closes this path.
        if (active.invalid || !active.built || active.same_class || active.sunk) broken=true;
        else if (s=="later" && !active.later) {
            active.later=true;
            ++later;
            if (active.replacement) ++refit_later;
        } else if (s=="returned" && active.later && !active.returned) {
            active.returned=true;
            ++returned;
            if (active.replacement) ++refit_returned;
        } else if (s=="sunk" && active.later) {
            active.sunk=true;
            ++sunk;
            if (active.replacement) ++refit_sunk;
        } else broken=true;
        if (stream && !broken) std::cout << r.day << " #" << opened << " " << s << std::endl;
    }

    void sample(const Record& r, Text row, bool stream) {
        if (r.file=="sihai_start.txt" && row=="ready") {
            if (!ready || navy || r.serial!=started || opened) broken=true;
            navy=true;
            return;
        }
        if (r.file!="sihai_fleet136.txt") return;
        if (!navy) { broken=true; return; }
        if (resumed && !opened && r.serial-started<=180) { ++stale; return; }
        unsigned stage=0;
        if (take(row,active.replacement?"choice ":"loss ") && active.opened==r.serial && !active.built) stage=1;
        else if (take(row,"build ") && active.built==r.serial) stage=2;
        else if (take(row,"close ") && r.serial==active.opened+180) stage=4;
        if (!active.opened || active.invalid || active.end_seen || !stage || (active.readings&stage) ||
            (active.readings&4)) { broken=true; return; }
        active.readings|=stage;
        Snapshot values{};
        if (!snapshot(row,values)) {
            ++unknowns;
            if (stream) std::cout << r.day << " #" << opened << " 观测值不可读\n";
            return;
        }
        // No views into the reusable line buffer survive this callback.
        if (values.back().front()=='-') ++missing_origin;
        else active.usable|=stage;
        if (stream) std::cout << r.day << " #" << opened << " " << r.message << std::endl;
    }

    void observe(const Record& r, bool stream) {
        auto s = r.message;
        if (r.serial < last) broken = true;
        if (r.serial != last) finish_day();
        last = r.serial;
        if (take(s,"SIHAI156 JOIN ")) { joins.read(r,s,stream); return; }
        if (r.file=="sihai_campaign.txt" && take(s,"SIHAI FRONT national hull lost ")) ++losses;
        if (r.file=="sh_refit139_interrupt") {
            if (take(s,"SIHAI REFIT replacement priority cancelled country=")) ++cancelled;
            else if (take(s,"SIHAI139 REFIT cancelled country=")) ++interrupted;
            return;
        }
        if (r.file=="sihai_refit.txt" && take(s,"SIHAI139 REFIT ")) {
            if (take(s,"scheduled country=")) ++scheduled;
            else if (take(s,"admitted country=")) ++admitted;
            else if (take(s,"exhausted country=")) ++exhausted;
            else broken=true;
            return;
        }
        if (r.file=="sihai_refit.txt" && take(s,"SIHAI141 REFIT partial in priority country=")) {
            ++partial_deliveries;
            ++priority;
            return;
        }
        if (r.file=="sihai_refit.txt" && take(s,"SIHAI REFIT ")) {
            if (take(s,"same family launched during war country=")) ++wartime;
            else if (take(s,"same family launched during handoff country=")) ++handoff;
            else if (take(s,"hull launched before review country=")) ++before;
            else if (take(s,"same family launched in priority country=")) ++priority;
            else if (take(s,"same family launched after priority without order attribution country=")) ++late;
            else if (take(s,"postwar replacement priority country=")) { ++choices; ++day_choices; }
            else if (take(s,"upgrade order observed country=")) ++upgrades;
            return;
        }
        if (take(s,"SIHAI138 NAVY ")) { sample(r,s,stream); return; }
        if (take(s,"SIHAI139 TRACK ")) { track(r,s,stream); return; }
        if (r.file=="sihai_fleet136.txt" && take(s,"SIHAI138 REFIT ")) {
            if (!navy) broken=true;
            else if (s=="busy") { ++busy; ++day_replies; }
            else if (s=="no_origin") { ++no_origin; ++day_replies; }
            else broken=true;
            return;
        }
        if (!take(s,"SIHAI136 FLEET ")) return;
        if (r.file=="sihai_start.txt" && s=="ready") {
            if (ready || opened || r.serial != started) broken = true;
            ready = r.serial;
            return;
        }
        if (r.file!="sihai_fleet136.txt") return;
        if (!ready) { broken = true; return; }
        if (active.end_seen && s!="close" && s!="refit_close") { broken=true; return; }
        // A load starts a new timeline. A pending pre-load sample is excluded
        // until a fresh open, even when the new date is identical to the old.
        if (resumed && !opened && s!="open" && s!="refit") {
            if (r.serial-started > 180 || !(s=="built" || s=="sameclass" ||
                s=="merging" || s=="joined" || s=="fought" || s=="together" || s=="lost" ||
                s=="close" || s=="refit_close" || s=="invalid")) broken = true;
            else ++stale;
            return;
        }
        if (s=="open" || s=="refit") {
            if (previous_open && r.serial-previous_open < 390) broken = true;
            previous_open = r.serial;
            if (active.opened) {
                if (r.serial-active.opened <= 180) broken = true;
                else ++incomplete;
            }
            active = Case{r.serial};
            if (s=="refit") {
                if (!navy) broken=true;
                active.replacement=true;
                ++refits;
                ++day_replies;
            }
            ++opened;
        } else if (!active.opened || r.serial-active.opened > 180) {
            broken = true;
        } else if (s=="close" || s=="refit_close") {
            if (active.replacement != (s=="refit_close")) broken=true;
            if (tracking && !active.end_seen) ++absent;
            if (active.invalid) {
                if (active.invalid != r.serial) broken = true;
                ++invalid;
            }
            else if (r.serial-active.opened != 180) broken = true;
            else if (!tracking || active.verified) {
                ++closed;
                if (tracking) ++verified;
                if (navy) {
                    unsigned expected = active.built ? 7 : 5;
                    if (active.usable!=expected) ++partial;
                    else if (active.built) ++triples;
                    else ++paired;
                }
            }
            active = {};
        } else if (active.invalid) {
            broken = true;
        } else if (s=="invalid") {
            active.invalid = r.serial;
        } else if (active.lost) {
            broken = true;
        } else if (s=="built" && !active.built) {
            active.built = r.serial;
            ++built;
            if (active.replacement) ++refit_built;
            if (r.serial-active.opened < 90) ++first90;
        } else if (s=="sameclass" && active.built==r.serial && !active.same_class && !active.later
                   && !active.joined && !active.fought) {
            active.same_class = true;
            ++same_class;
            if (active.replacement) {
                ++refit_same;
                if (r.serial-active.opened<90) ++refit_within;
            }
            if (r.serial-active.opened < 90) ++first90_same;
        } else if (s=="merging" && active.built && !active.joined && !active.merging) {
            active.merging=true;
            ++merging;
        } else if (s=="joined" && active.built && !active.joined) {
            active.joined = true;
            ++joined;
            if (active.merging) ++merged_after;
            if (active.same_class) ++same_joined;
            if (active.replacement && active.same_class) ++refit_joined;
        } else if (s=="fought" && active.built && !active.fought) {
            active.fought = true;
            ++fought;
        } else if (s=="together" && active.joined && active.fought && !active.together) {
            active.together = true;
            ++together;
            if (active.same_class) ++same_together;
            if (active.replacement && active.same_class) ++refit_together;
        } else if (s=="lost" && active.built) {
            active.lost = true;
            ++lost;
            if (active.joined) ++lost_after_join;
            if (active.replacement && active.same_class) ++refit_lost;
        } else {
            broken = true;
        }
        if (stream && !broken) std::cout << r.day << " #" << opened << " " << s << std::endl;
    }

    int report(Count segments) const {
        std::cout << "仅统计最近的第 " << segments << " 个游戏时间段。"
                  << (resumed ? "读档前记录不参与配对。\n" : "\n")
                  << "原有记录　战线损舰 " << losses << "，战时同类舰完工 " << wartime
                  << "，交接期同类完工 " << handoff << "，复议前完工 " << before
                  << "，战后选择补造 " << choices << "，优先期同类完工 " << priority
                  << "，优先期后仍在追踪的同类完工 " << late
                  << "，现役舰升级命令 " << upgrades << "。各项独立计数。\n";
        if (partial_deliveries)
            std::cout << "优先期同类完工中有 " << partial_deliveries << " 次只补回部分战损，未提前结束优先期。\n";
        if (tracking || cancelled || scheduled || admitted || exhausted || interrupted)
            std::cout << "战后另约复查 " << scheduled << "，复查通过 " << admitted << "，复查仍不允许 "
                      << exhausted << "，复查前中断 " << interrupted << "。补造优先期提前终止 "
                      << cancelled << "，不表示船坞撤单。\n";
        joins.report(resumed);
        if (broken || active.invalid || active.end_seen) {
            std::cerr << "日期、对象观察期或事件顺序不完整，停止归因。\n";
            return 2;
        }
        if (!ready) {
            std::cout << "未见本次舰体追踪启动记录，无法核对归队与参战。\n";
            return 3;
        }
        bool expired = active.opened && last-active.opened > 180;
        std::cout << "受损舰队观察　开始 " << opened << "，满期确认 " << closed
                  << "，对象失效 " << invalid << "，缺少结束记录 " << incomplete+expired
                  << "，仍在观察 " << (active.opened && !expired)
                  << "，读档后排除的旧事件 " << stale << "\n"
                  << "每案首艘符合条件的完工军舰　交付 " << built << "，进入原舰队 " << joined
                  << "，在任意本国舰队参战 " << fought << "，随原舰队参战 " << together << "。\n"
                  << "其中与损失舰种相同　交付 " << same_class << "，进入原舰队 " << same_joined
                  << "，随原舰队参战 " << same_together << "。\n"
                  << "取样后不足 90 天完工 " << first90 << "，其中同类 " << first90_same
                  << "。90 至 180 天完工 " << built-first90 << "，其中同类 " << same_class-first90_same << "。\n"
                  << "确认新舰再损 " << lost << "，其中曾归队 " << lost_after_join << "。\n"
                  << "同一舰体的已发生事件保留，即使之后对象失效。未观察到不等于没有发生。\n";
        if (navy) {
            std::cout << "按损舰时取样 " << opened-refits << "，另按战后选择补造时取样 " << refits
                      << "。选择后因冷却跳过 " << busy << "，原舰队或舰型未核清 " << no_origin << "。\n"
                      << "按日汇总补造选择与取样结果，少记结果 " << unanswered << "，多记结果 " << unmatched
                      << "。同日数量相等不能确认同一国家。\n"
                      << "补造选择样本中首艘完工 " << refit_built << "，其中同类 " << refit_same
                      << "。同类中不足 90 天完工 " << refit_within << "，进入原舰队 " << refit_joined
                      << "，随原队参战 " << refit_together << "，再次损失 " << refit_lost << "。\n"
                      << "新舰所在舰队有合并令 " << merging << "，之后确认新舰归原队 " << merged_after
                      << "。合并令本身未指明目标。\n"
                      << "有效满期样本中，起止两次记录完整且未见完工 " << paired
                      << "，起点、完工、期末三次记录完整 " << triples << "，缺项 " << partial
                      << "。各期数值不可读 " << unknowns << "，原舰队数量未知 " << missing_origin << "。\n"
                      << "分类支出可能包含维护或其他舰船。不能用库存变化推断单笔造舰扣费。\n";
        }
        if (tracking) {
            std::cout << "首舰异类后另见首艘同类 " << later << "，其中归原队 " << returned
                      << "，再损 " << sunk << "。两类样本均只跟踪至起点后 180 天。\n"
                      << "其中战后补造样本后续同类 " << refit_later << "，归原队 " << refit_returned
                      << "，再损 " << refit_sunk << "。\n"
                      << "有效满期与结案标记吻合 " << verified << "。含失效案件的结案回读缺失 " << absent
                      << "，不可读 " << unreadable << "，与逐条记录冲突 " << conflicts << "。\n";
        } else std::cout << "旧观察版本没有独立结案回读，不统计异类首舰之后的同类舰。\n";
        if (incomplete || expired || conflicts) return 2;
        return partial || unknowns || missing_origin || unanswered || unmatched || absent || unreadable || joins.rejected ? 3 : 0;
    }
};
} // namespace

int main(int argc, char** argv) {
    const bool stream = argc==2 && Text(argv[1])=="--stream";
    if (argc!=1 && !stream) { std::cerr << "sihai-fleet [--stream] < game.log\n"; return 64; }
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    Run run;
    Count segments=0, line_number=0;
    std::array<char, 65536> buffer{};
    std::cout << "只读舰队记录。未连接增援命令、船坞订单或扣款接口。" << std::endl;
    while (std::cin.getline(buffer.data(),buffer.size())) {
        if (std::cin.eof()) break; // a partially flushed trailing record
        Record r;
        r.line_number=++line_number;
        const Text line(buffer.data(),static_cast<std::size_t>(std::cin.gcount()-1));
        if (!parse(line, r)) {
            // A damaged marker must not silently erase a delivery or a timeline boundary.
            if ((line.find("events/sihai_fleet136.txt") != Text::npos ||
                 line.find("events/sihai_start.txt") != Text::npos ||
                 line.find("common/scripted_effects/sihai_refit.txt") != Text::npos ||
                 line.find("events/sihai_refit.txt") != Text::npos)
                && (line.find(". SIHAI136 FLEET") != Text::npos ||
                    line.find(". SIHAI138 NAVY") != Text::npos ||
                    line.find(". SIHAI138 REFIT") != Text::npos ||
                    line.find(". SIHAI139 TRACK") != Text::npos ||
                    line.find(". SIHAI139 REFIT") != Text::npos ||
                    line.find(". SIHAI156 JOIN ") != Text::npos ||
                    line.find(". SIHAI141 REFIT partial in priority ") != Text::npos ||
                    line.find(". SIHAI REFIT ") != Text::npos ||
                    line.find(". SIHAI NATIVE RESUME") != Text::npos ||
                    line.find(". SIHAI START ") != Text::npos)) run.broken = true;
            continue;
        }
        Text s=r.message;
        bool load = r.file=="sihai_start.txt" && take(s,"SIHAI NATIVE RESUME ");
        if (load || (r.file=="sihai_start.txt" && take(s,"SIHAI START "))) {
            run = {};
            run.resumed=load;
            run.started=r.serial;
            ++segments;
            if (stream) std::cout << r.day << " segment " << segments << std::endl;
        }
        if (segments) run.observe(r,stream);
    }
    if (std::cin.bad() || !std::cin.eof()) {
        std::cerr << "日志读取失败或单行超长，未输出结果。\n";
        return 2;
    }
    if (!segments) { std::cerr << "未找到四海开局或读档记录。\n"; return 4; }
    run.finish_day();
    return run.report(segments);
}
