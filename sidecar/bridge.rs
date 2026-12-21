//! Optional single-player, one-shot plan compiler. Paused isolated session:
//! effect sh_bridge39_export = yes
//! bridge /absolute/path/to/game.log > NEW_FILE (inspect before a manual run).
//! No command injection, file writes, save access, environment or network APIs.
use std::{collections::BTreeSet, env, fs, path::PathBuf};

type Ticket = [u16; 4];
type Facts = BTreeSet<String>;
const AXES: [&str; 4] = ["home", "lab", "edge", "exchange"];
const INPUTS: &[&str] = &[
    "early", "late", "low", "fragile", "risk", "open", "mixed", "dependent",
    "research", "settle", "pact", "thin", "reserve", "surplus", "connected",
    "uneasy", "joint", "border", "gap_technology", "gap_fleet", "gap_economy",
];

fn known(s: &str) -> bool {
    INPUTS.contains(&s) || s.split_once('_').is_some_and(|(a,b)| {
        AXES.contains(&a) && matches!(b, "ethic" | "civic" | "authority")
    })
}

// Accept rounded integers or values with a zero fraction. No string from
// a save, country name or console line is interpolated into executable text.
fn ticket(field: &str) -> Result<Ticket, &'static str> {
    let mut id = [0; 4];
    let mut parts = field.split_whitespace();
    for cell in &mut id {
        let raw = parts.next().ok_or("missing ticket")?;
        let (whole, decimals) = raw.split_once('.').unwrap_or((raw, ""));
        if whole.len() != 3 || !decimals.bytes().all(|c| c == b'0') {
            return Err("unsupported ticket format");
        }
        *cell = whole.parse::<u16>().map_err(|_| "invalid ticket")?;
        if !(100..=999).contains(cell) { return Err("ticket range"); }
    }
    if parts.next().is_some() { return Err("extra ticket fields"); }
    Ok(id)
}

fn decode(text: &str) -> Result<Vec<(Ticket, Facts)>, &'static str> {
    let mut result = Vec::new();
    let mut ids = BTreeSet::new();
    let mut row: Option<(Ticket, Facts)> = None;
    let mut inside = false;
    let mut finished = false;
    let mut date = "";
    for line in text.lines() {
        let Some((prefix, token)) = line.split_once(". SIHAI39 ") else { continue };
        if !prefix.contains("] Log effect, common/scripted_effects/sihai_bridge.txt:") { continue; }
        let stamp = prefix.split_once("] Log effect,").ok_or("missing date")?.0
            .rsplit_once('[').ok_or("missing date")?.1;
        if token == "BEGIN" {
            if inside { return Err("nested batch"); }
            result.clear();
            ids.clear();
            date = stamp;
            inside = true;
            finished = false;
            continue;
        }
        if token.starts_with("ADVICE ") && !inside { continue; }
        if !inside || date != stamp { return Err("out of frame record"); }
        if let Some(fields) = token.strip_prefix("ROW ") {
            let id = ticket(fields)?;
            if row.is_some() || !ids.insert(id) || ids.len() > 512 {
                return Err("ambiguous request");
            }
            row = Some((id, Facts::new()));
        } else if token == "DONE" {
            result.push(row.take().ok_or("orphan end")?);
        } else if token == "END" {
            if row.is_some() { return Err("unfinished request"); }
            inside = false;
            finished = true;
        } else if !known(token) || !row.as_mut().ok_or("missing row")?.1.insert(token.to_owned()) {
            return Err("invalid observation");
        }
    }
    if !finished || result.is_empty() { return Err("no complete eligible batch"); }
    Ok(result)
}

// Local, additive opportunity costs. Distinct social axes outrank one
// observation. Missing intelligence never implies safety or weakness.
fn choose(f: &Facts) -> Option<&'static str> {
    let has = |s: &str| f.contains(s);
    let n = |s: &str| i32::from(has(s));
    if has("early") && has("late") || has("open") && has("risk") { return None; }
    let pressure = n("border") + n("gap_fleet") + n("risk") * (1 - n("mixed"));
    let mut best = 0;
    let mut goal = None;
    for axis in AXES {
        let cost = match axis {
            "home" => 6*n("low") + 2*n("fragile") + 2*n("gap_economy")
                      + n("dependent") + pressure*n("thin"),
            "lab" if has("research") && !has("low") =>
                2*n("gap_technology") + n("surplus") + n("pact") + n("late") - pressure,
            "edge" if has("settle") && !has("low") =>
                2*n("early") + n("reserve") + n("surplus") - 2*n("fragile") - pressure*(1+n("thin")),
            "exchange" if has("connected") && !has("low") =>
                2*n("joint") + n("open")*(1-n("mixed")) + n("pact") - 2*n("uneasy") - pressure,
            _ => continue,
        };
        let score = cost + 3*n(&format!("{axis}_ethic")) + 3*n(&format!("{axis}_civic"))
                         + 2*n(&format!("{axis}_authority"));
        if score > best { goal = Some(axis); best = score; }
        else if score == best { goal = None; }
    }
    goal
}

fn main() -> Result<(), &'static str> {
    let mut args = env::args_os().skip(1);
    let path = PathBuf::from(args.next().ok_or("bridge /absolute/path/to/game.log")?);
    if args.next().is_some() || !path.is_absolute() || path.file_name() != Some("game.log".as_ref()) {
        return Err("expected one absolute game.log path");
    }
    let meta = path.symlink_metadata().map_err(|_| "metadata")?;
    if !meta.is_file() || meta.len() > 128*1024*1024 { return Err("invalid input"); }
    let log = fs::read_to_string(&path).map_err(|_| "read log")?;
    if log.len() as u64 != meta.len() || !log.ends_with('\n') { return Err("unstable log"); }
    let mut orders = String::new();
    for (id, facts) in decode(&log)? {
        let Some(axis) = choose(&facts) else { continue };
        orders.push_str("every_country = {\n    limit = { has_country_flag = sh_ticket39\n");
        for (key,value) in ['a','b','c','d'].into_iter().zip(id) {
            orders.push_str(&format!("        check_variable = {{ which = sh_ticket39_{key} value = {value} }}\n"));
        }
        orders.push_str(&format!("    }}\n    sh_bridge39_accept = {{ AXIS = {axis} }}\n}}\n"));
    }
    if orders.is_empty() { return Err("no clear preference"); }
    print!("{orders}");
    Ok(())
}
