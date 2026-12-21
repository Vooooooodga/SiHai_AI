//! Mandatory Rust coordinator. Only the verified host may publish decisions.
//! bridge --play SOURCE NEW_PROFILE PROTECTED_ENTRY FIRST_YEAR YEARS TIMEOUT_SECONDS
mod runtime;
mod heartbeat;
mod profile;
mod schedule;
use std::{collections::BTreeSet, env};

type Ticket = [u16; 4];
type Proposals = std::collections::BTreeMap<Ticket, &'static str>;
type Facts = BTreeSet<String>;
const AXES: [&str; 4] = ["home", "lab", "edge", "exchange"];
const INPUTS: &[&str] = &[
    "aim_home", "aim_exchange", "aim_lab", "aim_edge", "stalled", "committed", "extended",
    "early", "late", "low", "fragile", "risk", "open", "mixed", "dependent",
    "research", "settle", "pact", "thin", "reserve", "surplus", "connected",
    "uneasy", "joint", "border", "gap_technology", "gap_fleet", "gap_economy",
];

fn known(s: &str) -> bool {
    INPUTS.contains(&s) || s.split_once('_').is_some_and(|(a,b)| {
        AXES.contains(&a) && matches!(b, "ethic" | "civic" | "authority" | "intense" | "temper" | "context" | "prefer" | "avoid" | "strain" | "path" | "blocked" | "miss" | "repeat")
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
        if !inside && (token.starts_with("ADVICE ") || token.starts_with("VETO ")) { continue; }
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
    if !finished { return Err("no complete batch"); }
    Ok(result)
}

// Local, additive opportunity costs. Distinct social axes outrank one
// observation. Missing intelligence never implies safety or weakness.
fn choose(f: &Facts, ticket: Ticket) -> Option<&'static str> {
    let has = |s: &str| f.contains(s);
    let n = |s: &str| i32::from(has(s));
    if has("early") && has("late") || has("open") && has("risk") { return None; }
    let mut current = AXES.into_iter().filter(|a| has(&format!("aim_{a}")));
    let incumbent = current.next();
    if current.next().is_some() { return None; }
    // Do not push an active plan out of its term, even if the new
    // ranking changes. A failed project is reconsidered by the game.
    if has("committed") && (has("stalled") || has("extended")) { return None; }
    let pressure = n("border") + n("gap_fleet") + n("risk") * (1 - n("mixed"));
    let mut best = (i32::MIN, 0u16, 0usize);
    let mut goal = None;
    for (index, axis) in AXES.into_iter().enumerate() {
        if has(&format!("{axis}_blocked")) { continue; }
        if has("committed") && incumbent != Some(axis) { continue; }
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
        let continuity = if Some(axis) == incumbent && !has("stalled") { 2 } else { 0 };
        // A missed opportunity says nothing about other countries. Cool down
        // repeated misses only after the existing commitment is released.
        if !has("committed") && has(&format!("{axis}_repeat")) { continue; }
        let score = cost + continuity - 3*n(&format!("{axis}_miss")) + 3*n(&format!("{axis}_ethic")) + 3*n(&format!("{axis}_civic"))
                         + 2*n(&format!("{axis}_authority"))
                         + n(&format!("{axis}_intense")) + n(&format!("{axis}_temper"))
                         + 2*n(&format!("{axis}_context")) + n(&format!("{axis}_prefer"))
                         - n(&format!("{axis}_avoid")) - 2*n(&format!("{axis}_strain"))
                         + 2*n(&format!("{axis}_path"))*(1-n(&format!("{axis}_strain")));
        // Only break exact ties with independent draws already on the request.
        let rank = (score, ticket[index], index);
        if score >= 0 && rank > best { goal = Some(axis); best = rank; }
    }
    goal
}

fn main() -> Result<(), &'static str> {
    let mut args = env::args_os().skip(1);
    if args.next().as_deref() != Some(std::ffi::OsStr::new("--play")) {
        return Err("expected --play SOURCE NEW_PROFILE PROTECTED_ENTRY FIRST_YEAR YEARS TIMEOUT_SECONDS");
    }
    schedule::start(args)
}

fn compile(log: &str) -> Result<(String, Proposals), &'static str> {
    let mut orders = String::from("if = { limit = { sh_player28 = yes }\n");
    let mut plans = Proposals::new();
    for (id, facts) in decode(log)? {
        let Some(axis) = choose(&facts, id) else { continue };
        if plans.is_empty() {
            orders.push_str(" every_country = { limit = { has_country_flag = sh_ticket39 is_ai = yes }\n");
            orders.push_str("  if = { limit = {\n");
        } else {
            orders.push_str("  else_if = { limit = {\n");
        }
        for (key,value) in ['a','b','c','d'].into_iter().zip(id) {
            orders.push_str(&format!("    check_variable = {{ which = sh_ticket39_{key} value = {value} }}\n"));
        }
        orders.push_str(&format!("  }} sh_bridge39_accept = {{ AXIS = {axis} }} }}\n"));
        plans.insert(id,axis);
    }
    if !plans.is_empty() { orders.push_str(" }\n"); }
    orders.push_str(" log = SIHAI39_IMPORTED\n}\n");
    Ok((orders,plans))
}
