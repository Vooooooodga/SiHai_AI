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
    "lab_short", "edge_short", "repair_review",
    "front_clear", "front_advantage", "multiple_wars",
    "civil", "muster", "war", "recover", "exposed", "loss", "ally_call",
    "industry", "exhausted", "cautious", "bold", "solidarity", "prior_relief", "prior_press", "home_contact",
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
        } else if token == "END" {
            if row.is_some() { return Err("unfinished request"); }
            inside = false;
            finished = true;
        } else {
            // Repeated identical log messages can disappear within one tick.
            // Every observation, including the terminator, identifies its row.
            let (fact, fields) = token.split_once(' ').ok_or("untagged observation")?;
            let (id, facts) = row.as_mut().ok_or("missing row")?;
            if ticket(fields)? != *id { return Err("wrong observation ticket"); }
            if fact == "DONE" {
                result.push(row.take().ok_or("orphan end")?);
            } else if !known(fact) || !facts.insert(fact.to_owned()) {
                return Err("invalid observation");
            }
        }
    }
    if !finished { return Err("no complete batch"); }
    Ok(result)
}

// The first draw is partitioned by row type, with only 450 possible
// values per population. Use the same 450 buckets on every axis.
// All four original values remain intact for routing and receipts.
fn tie_draws([a,b,c,d]: Ticket) -> Ticket {
    [(a-100)%450, (b-100)/2, (c-100)/2, (d-100)/2]
}

// Non-civil reviews never pick a target or grant spending authority.
// Countries report their own readiness. Only a current call permits relief.
fn posture(f: &Facts, ticket: Ticket) -> &'static str {
    let has = |k: &str| f.contains(k);
    let n = |k: &str| i32::from(has(k));
    let strained = has("low") || !has("industry") || has("exhausted") || has("exposed");
    if has("recover") {
        return if !strained && has("loss") && (!has("fragile") || has("bold")) {
            "repair"
        } else { "supply" };
    }
    if has("muster") {
        return if strained || has("loss") || (has("fragile") && !has("bold")) {
            "hold"
        } else { "prepare" };
    }
    if strained || has("home_contact") || has("multiple_wars") { return "guard"; }
    let guard = 2 + 3*n("cautious") + 2*n("loss") + n("fragile") + n("thin");
    let relief = if has("ally_call") && !has("thin") {
        3 + 3*n("solidarity") + n("prior_relief") - 2*n("loss")
    } else { -1 };
    let press = if has("front_clear") && (has("front_advantage") || has("bold"))
        && !has("loss") && !has("fragile") && !has("thin") {
        2 + 3*n("bold") + n("prior_press") + n("front_advantage")
    } else { -1 };
    let ticket = tie_draws(ticket);
    [(guard,ticket[0],"guard"),(relief,ticket[1],"relief"),(press,ticket[2],"press")]
        .into_iter().max().unwrap().2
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
    if has("committed") && (has("stalled") || has("extended") || has("repair_review")) { return None; }
    let pressure = n("border") + n("gap_fleet") + n("risk") * (1 - n("mixed"));
    let ticket = tie_draws(ticket);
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
        // One missing prerequisite costs less than a strong cultural
        // preference. Existing commitments may still prepare their inputs.
        let input_cost = if !has("committed") && has(&format!("{axis}_short")) { 2 } else { 0 };
        let score = cost - input_cost + continuity - 3*n(&format!("{axis}_miss")) + 3*n(&format!("{axis}_ethic")) + 3*n(&format!("{axis}_civic"))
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
    let resume = match args.next().as_deref().and_then(|mode| mode.to_str()) {
        Some("--play") => false,
        Some("--resume") => true,
        _ => return Err("expected --play or --resume followed by SOURCE NEW_PROFILE ENTRY FIRST_YEAR YEARS TIMEOUT_SECONDS"),
    };
    schedule::start(args,resume)
}

fn compile(log: &str, civil_window: bool) -> Result<(String, Proposals), &'static str> {
    let mut orders = String::from("if = { limit = { sh_player28 = yes }\n");
    let mut plans = Proposals::new();
    for (id, facts) in decode(log)? {
        let modes = ["civil","war","muster","recover"].into_iter().filter(|m| facts.contains(*m)).count();
        if modes != 1 || (facts.contains("civil") && !civil_window) {
            return Err("ambiguous or off-calendar strategic state");
        }
        if (id[0] < 550) != facts.contains("civil") {
            return Err("wrong request class for ticket");
        }
        let axis = if facts.contains("civil") {
            let Some(plan) = choose(&facts,id) else { continue };
            plan
        } else { posture(&facts,id) };
        plans.insert(id,axis);
    }
    if !plans.is_empty() {
        orders.push_str(" every_country = { limit = { has_country_flag = sh_ticket39 is_ai = yes }\n");
        let mut rows: Vec<_> = plans.iter().map(|(&ticket,&axis)| (ticket,axis)).collect();
        route(&mut orders, &mut rows, 0);
        orders.push_str(" }\n");
    }
    orders.push_str(" log = SIHAI39_IMPORTED\n}\n");
    Ok((orders,plans))
}

// Split near the median on a coordinate with a real gap. Equal values
// always go to the same child. Bound script nesting even on skewed data.
fn route(out: &mut String, rows: &mut [(Ticket, &'static str)], depth: usize) {
    let keys = ['a','b','c','d'];
    if rows.len() > 6 && depth < 8 {
        let n = rows.len();
        for (index,key) in keys.into_iter().enumerate() {
            rows.sort_unstable_by_key(|(ticket,_)| ticket[index]);
            let cut = (1..n)
                .filter(|&i| rows[i-1].0[index] < rows[i].0[index])
                .min_by_key(|&i| (2*i).abs_diff(n));
            if let Some(i) = cut.filter(|&i| i*4 >= n && (n-i)*4 >= n) {
                let split = rows[i].0[index];
                out.push_str(&format!("if = {{ limit = {{ check_variable = {{ which = sh_ticket39_{key} value < {split} }} }}\n"));
                let (left,right) = rows.split_at_mut(i);
                route(out,left,depth+1);
                out.push_str("}\nelse = {\n");
                route(out,right,depth+1);
                out.push_str("}\n");
                return;
            }
        }
    }
    // A bucket is not an identity check. Unmatched tickets take no action.
    for (i,&(id,axis)) in rows.iter().enumerate() {
        if i != 0 { out.push_str("else_"); }
        out.push_str("if = { limit = {\n");
        for (key,value) in keys.into_iter().zip(id) {
            out.push_str(&format!(" check_variable = {{ which = sh_ticket39_{key} value = {value} }}\n"));
        }
        let effect = if AXES.contains(&axis) { "sh_bridge39_accept" } else { "sh_posture42_accept" };
        out.push_str(&format!("}} {effect} = {{ AXIS = {axis} }} }}\n"));
    }
}
