"""Read selected historical Stellaris excerpts. Run with python3 -B tools/review_inquiry_records.py."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Cohort provenance: experiments/{followup,attribution}/LIVE.zh.md and receipt/README.md.
GROUPS = {
    "followup": ("X1 X2 X3 X4 X5", "X6"),
    "attribution": ("Y1 Y2 Y3 Y4", "Y5"),
    "receipt": ("Z1", ""),
}
EVENT = re.compile(
    r"\[(\d+)\.(\d+)\.(\d+)\] Log effect, .*?file: events/(\w+)\.txt "
    r"line: \d+\. (SIHAI|SHLAB [XYZ]) (.+)$"
)
ACTIONS = re.compile(
    r"ASK|DECLINED|SPARE|FOLLOW UP|NO UPDATE|RECOVERED|UNRESOLVED|"
    r"UPDATE HELD|UPDATE REVIEW|COOPERATIVE"
)
QA = {"controlled SPARE", "not eligible", "native stance changed", "native cooperative"}


def review(group, run, controlled):
    path = Path("experiments", group, run, "events.txt")
    print(f"\n{path}  {'受控局' if controlled else '独立观察局'}")
    try:
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        print("  记录不可读", error)
        return False
    days = {}
    last = -1
    valid = True
    parsed = 0
    for number, line in enumerate(lines, 1):
        match = EVENT.search(line)
        if not match:
            if " SIHAI " in line or " SHLAB " in line:
                print(f"  L{number} 未解析，结果可能不完整")
                valid = False
            continue
        parsed += 1
        year, month, date = map(int, match.group(1, 2, 3))
        day = (year - 2200) * 360 + (month - 1) * 30 + date - 1
        if day < last:
            print(f"  L{number} 日期倒序，可能交错")
            valid = False
        last = day
        source, tag, message = match.group(4, 5, 6)
        if tag == "SIHAI":
            action = ACTIONS.match(message)
            if not action:
                continue
            label = action.group()
            if source == "contrast":
                label += "(测试入口)"
            elif source == "sihai":
                label += "(游戏事件)"
        elif message in QA or (day in (552, 553, 618, 638, 650)
                               and message in {"expansion", "cooperation", "locked"}):
            label = message
        else:
            continue
        days.setdefault(day, []).append((label, number))
    if not parsed:
        print("  缺少可解析记录")
        return False
    for day, rows in days.items():
        print(f"  D{day}", " / ".join(f"{name} L{n}" for name, n in rows))
    if not days:
        print("  摘录未见相关事件")
    if controlled:
        required = {71: "ASK", 101: "SPARE", 552: "expansion", 650: "姿态"}
        for day, key in required.items():
            options = {"expansion", "cooperation"} if key == "姿态" else {key}
            if not any(name.split("(")[0] in options for name, _ in days.get(day, [])):
                print(f"  缺少 D{day} {key} 读数")
                valid = False
        confirmed = [d for d, rows in days.items()
                     if {"native stance changed", "native cooperative", "COOPERATIVE"}
                     <= {name.split("(")[0] for name, _ in rows}]
        print("  原版通知与四海合作记录同日出现", confirmed or "未见完整组合")
    return valid


def main():
    print("D0 = 2200.1.1。按原行序列出，同行日期仅表示同日，消息与政策日志可能交错。")
    print("受控局首问由干预引出。游戏事件入口不等于自然开局。controlled SPARE 为直接送入。")
    print("不按匿名国名配对。未见记录不能认定未发生，NO UPDATE 是显式缺报。")
    print("Z1 退出异常。各局不用于估计自然频率、矿物交付或收益。")
    valid = True
    for group, (tests, observations) in GROUPS.items():
        for run in tests.split() + observations.split():
            valid &= review(group, run, run in tests.split())
    return int(not valid)


if __name__ == "__main__":
    raise SystemExit(main())
