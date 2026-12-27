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
    if (!take(s,"file: events/")) return true; // date only, no evidence of delivery
    end = s.find(" line: ");
    if (end == Text::npos) return false;
    r.file = s.substr(0,end);
    s.remove_prefix(end+7);
    if (!number(s,'.',line) || !take(s," ")) return false;
    r.message = s;
    return true;
}

struct Case {
    int opened = 0, built = 0, invalid = 0;
    bool joined = false, fought = false, lost = false;
    bool same_class = false, together = false;
};

struct Run {
    int started = 0, last = 0, ready = 0, previous_open = 0;
    bool resumed = false, broken = false;
    Count losses = 0, wartime = 0, before = 0, priority = 0, upgrades = 0;
    Count opened = 0, closed = 0, invalid = 0, stale = 0, incomplete = 0;
    Count built = 0, same_class = 0, joined = 0, fought = 0, together = 0;
    Count first90 = 0, first90_same = 0, lost = 0, lost_after_join = 0;
    Count same_joined = 0, same_together = 0;
    Case active;

    void observe(const Record& r, bool stream) {
        auto s = r.message;
        if (r.serial < last) broken = true;
        last = r.serial;
        if (r.file=="sihai_campaign.txt" && take(s,"SIHAI FRONT national hull lost ")) ++losses;
        if (r.file=="sihai_refit.txt" && take(s,"SIHAI REFIT ")) {
            if (take(s,"same family launched during war country=")) ++wartime;
            else if (take(s,"hull launched before review country=")) ++before;
            else if (take(s,"same family launched in priority country=")) ++priority;
            else if (take(s,"upgrade order observed country=")) ++upgrades;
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
        // A load starts a new timeline. A pending pre-load sample is excluded
        // until a fresh open, even when the new date is identical to the old.
        if (resumed && !opened && s!="open") {
            if (r.serial-started > 180 || !(s=="built" || s=="sameclass" ||
                s=="joined" || s=="fought" || s=="together" || s=="lost" ||
                s=="close" || s=="invalid")) broken = true;
            else ++stale;
            return;
        }
        if (s=="open") {
            if (previous_open && r.serial-previous_open < 390) broken = true;
            previous_open = r.serial;
            if (active.opened) {
                if (r.serial-active.opened <= 180) broken = true;
                else ++incomplete;
            }
            active = Case{r.serial};
            ++opened;
        } else if (!active.opened || r.serial-active.opened > 180) {
            broken = true;
        } else if (s=="close") {
            if (active.invalid) {
                if (active.invalid != r.serial) broken = true;
                ++invalid;
            }
            else if (r.serial-active.opened != 180) broken = true;
            else ++closed;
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
            if (r.serial-active.opened <= 90) ++first90;
        } else if (s=="sameclass" && active.built==r.serial && !active.same_class
                   && !active.joined && !active.fought) {
            active.same_class = true;
            ++same_class;
            if (r.serial-active.opened <= 90) ++first90_same;
        } else if (s=="joined" && active.built && !active.joined) {
            active.joined = true;
            ++joined;
            if (active.same_class) ++same_joined;
        } else if (s=="fought" && active.built && !active.fought) {
            active.fought = true;
            ++fought;
        } else if (s=="together" && active.joined && active.fought && !active.together) {
            active.together = true;
            ++together;
            if (active.same_class) ++same_together;
        } else if (s=="lost" && active.built) {
            active.lost = true;
            ++lost;
            if (active.joined) ++lost_after_join;
        } else {
            broken = true;
        }
        if (stream && !broken) std::cout << r.day << " #" << opened << " " << s << std::endl;
    }

    int report(Count segments) const {
        std::cout << "仅统计最近的第 " << segments << " 个游戏时间段。"
                  << (resumed ? "读档前记录不参与配对。\n" : "\n")
                  << "原有记录　战线损舰 " << losses << "，战时同类舰完工 " << wartime
                  << "，复议前完工 " << before << "，优先期完工 " << priority
                  << "，现役舰升级命令 " << upgrades << "。各项独立计数。\n";
        if (broken || active.invalid) {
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
                  << "损失后 0 至 90 天完工 " << first90 << "，其中同类 " << first90_same
                  << "。91 至 180 天完工 " << built-first90 << "，其中同类 " << same_class-first90_same << "。\n"
                  << "确认新舰再损 " << lost << "，其中曾归队 " << lost_after_join << "。\n"
                  << "同一舰体的已发生事件保留，即使之后对象失效。未观察到不等于没有发生。\n";
        return incomplete || expired ? 2 : 0;
    }
};
} // namespace

int main(int argc, char** argv) {
    const bool stream = argc==2 && Text(argv[1])=="--stream";
    if (argc!=1 && !stream) { std::cerr << "sihai-fleet [--stream] < game.log\n"; return 64; }
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    Run run;
    Count segments=0;
    std::array<char, 65536> buffer{};
    std::cout << "只读舰队记录。未连接增援命令、船坞订单或扣款接口。" << std::endl;
    while (std::cin.getline(buffer.data(),buffer.size())) {
        if (std::cin.eof()) break; // a partially flushed trailing record
        Record r;
        const Text line(buffer.data(),static_cast<std::size_t>(std::cin.gcount()-1));
        if (!parse(line, r)) {
            // A damaged marker must not silently erase a delivery or a timeline boundary.
            if ((line.find("events/sihai_fleet136.txt") != Text::npos ||
                 line.find("events/sihai_start.txt") != Text::npos)
                && (line.find(". SIHAI136 FLEET") != Text::npos ||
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
    return run.report(segments);
}
