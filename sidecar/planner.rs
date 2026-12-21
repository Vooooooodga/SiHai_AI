//! Annual recommendations only. No save access, command writer, or network.
use std::{
    collections::{BTreeMap, BTreeSet},
    env,
    fs::File,
    io::{BufRead, BufReader},
    path::PathBuf,
};

const MODES: &[&str] = &["develop", "recover", "mobilize", "war", "emergency"];
const AIMS: &[&str] = &["edge", "lab", "exchange", "home", "undecided"];
const NEEDS: &[&str] = &[
    "risk2", "risk6", "risk12", "risk24", "ration", "inputs", "solvent",
];
const SLOTS: &[&str] = &["busy", "wait", "alert", "open_slot", "restricted"];

const GAPS: &[&str] = &[
    "gap_energy",
    "gap_minerals",
    "gap_food",
    "gap_alloys",
    "gap_consumer_goods",
    "gap_none",
    "gap_urgent",
];

const FOCUS: &[&str] = &[
    "focus_energy",
    "focus_food",
    "focus_minerals",
    "focus_consumer_goods",
    "focus_blocked",
    "focus_free",
];

#[derive(Default)]
struct History {
    date: i32,
    aim: String,
    constrained: u8,
    gap: Option<String>,
    gap_streak: u32,
}
struct Frame {
    date: i32,
    label: String,
    values: Vec<String>,
}

fn advise(f: &Frame, h: &mut History) -> &'static str {
    let v = &f.values;
    let (aim, mode, need, slot) = (v[0].as_str(), v[1].as_str(), v[2].as_str(), v[3].as_str());
    let constrained = matches!(need, "risk6" | "risk12" | "ration" | "inputs");
    // Count consecutive annual observations only. A gap or new aim resets evidence.
    h.constrained = if !constrained {
        0
    } else if h.aim == aim && f.date - h.date == 360 {
        h.constrained.saturating_add(1)
    } else {
        1
    };
    // The general pressure series may span different goods; never treat
    // it as repeated evidence of one specific bottleneck.
    let gap = v
        .get(4)
        .map(String::as_str)
        .filter(|g| !matches!(*g, "gap_none" | "gap_urgent"));
    h.gap_streak = match gap {
        None => 0,
        Some(g) if h.aim == aim && f.date - h.date == 360 && h.gap.as_deref() == Some(g) => {
            h.gap_streak + 1
        }
        Some(_) => 1,
    };
    h.gap = gap.map(str::to_owned);
    h.date = f.date;
    h.aim = aim.to_owned();
    // Actual admission takes precedence over a long-term goal. Avoid
    // recommending a second intervention if the engine can use this focus.
    if let Some(focus) = v.get(5) {
        match focus.as_str() {
            "focus_blocked" => return "inspect_rejected_focus",
            "focus_energy" => return "verify_energy_income_then_resume",
            "focus_food" => return "verify_food_income_then_resume",
            "focus_minerals" => return "verify_mineral_income_then_resume",
            "focus_consumer_goods" => return "verify_civilian_supply_then_resume",
            _ if need == "risk2" => return "inspect_missing_emergency_focus",
            _ => {}
        }
    }
    if need == "risk2" {
        return "secure_critical_supply";
    }
    if mode == "emergency" {
        return "defer_to_local_alarm";
    }
    if mode == "war" {
        return "retain_wartime_control";
    }
    if mode == "mobilize" {
        return "recheck_existing_target";
    }
    if slot == "busy" {
        return "await_project_review";
    }
    if mode == "recover" {
        return "repair_reserves";
    }
    if v.get(4).is_some_and(|g| g == "gap_urgent") {
        return "review_urgent_supply";
    }
    if h.gap_streak >= 2 {
        return match gap {
            Some("gap_energy") => "review_energy_balance",
            Some("gap_minerals") => "review_mineral_supply",
            Some("gap_food") => "review_food_supply",
            Some("gap_alloys") => "review_alloy_capacity",
            Some("gap_consumer_goods") => "review_consumer_goods_supply",
            _ => unreachable!("gap domain checked at input"),
        };
    }
    if v.len() == 4 && h.constrained >= 2 {
        return "review_stalled_inputs";
    }
    if constrained {
        return "restore_inputs";
    }
    if slot != "open_slot" || need == "risk24" {
        return "hold_and_review";
    }
    match aim {
        "edge" => "review_frontier_readiness",
        "lab" => "review_research_capacity",
        "exchange" => "review_exchange_capacity",
        "home" => "review_domestic_capacity",
        _ => "no_recommendation",
    }
}

fn day(s: &str) -> Result<i32, String> {
    let numbers = s
        .split('.')
        .map(str::parse::<i32>)
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| "date")?;
    match numbers.as_slice() {
        [y @ 1..=99999, m @ 1..=12, d @ 1..=30] => Ok(y * 360 + (m - 1) * 30 + d - 1),
        _ => Err("invalid game date".into()),
    }
}

fn main() -> Result<(), String> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    if args.len() != 1 {
        return Err("usage: planner /isolated/session/game.log".into());
    }
    let path = PathBuf::from(&args[0]);
    if path.file_name() != Some("game.log".as_ref())
        || !path
            .symlink_metadata()
            .map_err(|_| "log metadata")?
            .is_file()
    {
        return Err("expected a regular game.log".into());
    }
    let file = File::open(path).map_err(|_| "open log")?;
    let size = file.metadata().map_err(|_| "length")?.len();
    if size > 128 * 1024 * 1024 {
        return Err("log too large".into());
    }
    let mut reader = BufReader::new(file);
    let mut frames = Vec::new();
    let mut width = None;
    let mut active: Option<Frame> = None;
    let mut labels = BTreeSet::new();
    let mut previous = 0;
    let mut line = String::new();
    let mut total = 0;
    loop {
        line.clear();
        let n = reader.read_line(&mut line).map_err(|_| "log encoding")?;
        if n == 0 {
            break;
        }
        total += n as u64;
        if total > size || !line.ends_with('\n') {
            return Err("unfinished or growing session".into());
        }
        let Some((header, msg)) = line
            .trim_end_matches(['\r', '\n'])
            .split_once("] Log effect, ")
        else {
            continue;
        };
        if !header.contains("][effect_impl.cpp:") {
            continue;
        }
        let Some((_, date)) = header.rsplit_once("]: [") else {
            continue;
        };
        let date = day(date)?;
        if date < previous {
            return Err("game date moved backwards".into());
        }
        previous = date;
        let Some(msg) = msg.strip_prefix("file: events/sihai_plan.txt line: ") else {
            continue;
        };
        let Some((num, event)) = msg.split_once(". SIHAI FRAME ") else {
            continue;
        };
        if num.parse::<u32>().is_err() {
            return Err("bad source".into());
        }
        let (word, label) = event.split_once(' ').ok_or("missing label")?;
        if label.is_empty() || label.len() > 512 || label.chars().any(char::is_control) {
            return Err("bad label".into());
        }
        if word == "open" {
            if active.is_some() || !labels.insert((date / 360, label.to_owned())) {
                return Err("ambiguous country or duplicate year".into());
            }
            active = Some(Frame {
                date,
                label: label.to_owned(),
                values: vec![],
            });
            continue;
        }
        let f = active.as_mut().ok_or("orphan observation")?;
        if f.date != date || f.label != label {
            return Err("interleaved observations".into());
        }
        if (word == "end" && matches!(f.values.len(), 4 | 5))
            || (word == "end34" && f.values.len() == 6)
        {
            if f.values.get(5).is_some_and(|x| x != "focus_free")
                && (f.values[1] != "emergency" || f.values[2] != "risk2")
            {
                return Err("inconsistent emergency focus".into());
            }
            if *width.get_or_insert(f.values.len()) != f.values.len() {
                return Err("mixed annual record versions".into());
            }
            frames.push(active.take().unwrap());
        } else {
            let domain = [AIMS, MODES, NEEDS, SLOTS, GAPS, FOCUS]
                .get(f.values.len())
                .copied()
                .ok_or("extra value")?;
            if !domain.contains(&word) {
                return Err("unexpected field or sequence".into());
            }
            f.values.push(word.to_owned());
        }
    }
    if total != size
        || reader.get_ref().metadata().map_err(|_| "stat")?.len() != size
        || active.is_some()
        || frames.is_empty()
    {
        return Err("missing, changed or incomplete observations".into());
    }
    let mut countries = BTreeMap::new();
    // Preserve byte-compatible CSV for four-field sessions.
    let extra = if width == Some(6) {
        "gap,focus,gap_streak,"
    } else if width == Some(5) {
        "gap,gap_streak,"
    } else {
        ""
    };
    println!("year,month,day,session_label,aim,mode,need,slot,{extra}annual_streak,review_only");
    for f in &frames {
        let next = countries.len() + 1;
        let (id, h) = countries
            .entry(&f.label)
            .or_insert((next, History::default()));
        let action = advise(f, h);
        let gap_count = if width >= Some(5) {
            format!("{},", h.gap_streak)
        } else {
            String::new()
        };
        println!(
            "{},{},{},{},{},{gap_count}{},{}",
            f.date / 360,
            f.date % 360 / 30 + 1,
            f.date % 30 + 1,
            id,
            f.values.join(","),
            h.constrained,
            action
        );
    }
    Ok(())
}
