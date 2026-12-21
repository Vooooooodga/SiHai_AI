//! Mandatory Rust coordinator. Only the verified host may publish decisions.
//! bridge --play SOURCE NEW_PROFILE PROTECTED_ENTRY FIRST_YEAR YEARS TIMEOUT_SECONDS
mod runtime;
mod heartbeat;
mod link_report;
mod profile;
mod local_rules;
mod schedule;
use std::{collections::BTreeSet, env};

type Ticket = [u16; 4];
type Proposals = std::collections::BTreeMap<Ticket, &'static str>;
type Facts = BTreeSet<String>;
const AXES: [&str; 4] = ["home", "lab", "edge", "exchange"];
const INPUTS: &[&str] = &[
    "auth_democratic", "auth_oligarchic", "auth_dictatorial", "auth_imperial",
    "auth_corporate", "auth_hive", "auth_machine", "gestalt",
    "turnover", "ethic_militarist", "fanatic_militarist", "ethic_pacifist",
    "fanatic_pacifist", "ethic_materialist", "fanatic_materialist", "ethic_spiritualist",
    "fanatic_spiritualist", "ethic_egalitarian", "fanatic_egalitarian", "ethic_authoritarian",
    "fanatic_authoritarian", "ethic_xenophile", "fanatic_xenophile", "ethic_xenophobe",
    "fanatic_xenophobe", "civic_technocracy", "civic_crafters", "civic_merchants",
    "civic_death_cult", "civic_perfection", "civic_despoilers", "civic_warriors",
    "civic_diplomats", "civic_purifier", "civic_swarm", "civic_terminator",
    "civic_assimilator", "civic_servitor", "civic_empath", "civic_introspective",
    "war_attacker", "war_defender", "war_leader", "war_partner",
    "war_subject",
    "bio_hulls", "first_energy", "first_food", "first_minerals", "first_consumer_goods",
    "keep_energy", "keep_food", "keep_minerals", "keep_consumer_goods",
    "lab_short", "edge_short", "repair_review",
    "yield_energy", "yield_minerals", "yield_food", "yield_alloys", "yield_consumer_goods",
    "vacant_energy", "vacant_minerals", "vacant_food", "vacant_alloys", "vacant_consumer_goods",
    "front_clear", "front_advantage", "multiple_wars", "yard_open", "line_ready",
    "front_free", "aid_kept", "front_busy",
    "civil", "muster", "war", "recover", "exposed", "loss", "ally_call",
    "industry", "exhausted", "cautious", "bold", "solidarity", "prior_relief", "prior_press", "home_contact",
    "aim_home", "aim_exchange", "aim_lab", "aim_edge", "stalled", "committed", "extended",
    "early", "late", "low", "fragile", "risk", "open", "mixed", "contested", "revised", "dependent",
    "research", "settle", "pact", "thin", "reserve", "surplus", "connected",
    "site_colony", "site_post", "site_mega", "site_small", "site_inward",
    "site_review", "site_claim", "site_repeat", "site_costly",
    "site_post_unclear", "site_colony_unclear", "site_mega_unclear", "site_minerals",
    "trade_firm", "trade_pact", "trade_mutual", "trade_uncertain",
    "trade_federation", "trade_contract", "trade_assembly",
    "uneasy", "border", "gap_technology", "gap_fleet", "gap_economy",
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
    // Readiness gates precede preferences. Missing role data is neutral.
    let any = |keys: &[&str]| keys.iter().any(|key| has(key));
    let review = has("turnover") && any(&["auth_democratic", "auth_oligarchic"]);
    let industry_first = any(&["auth_corporate", "civic_merchants", "civic_crafters",
        "civic_technocracy", "civic_introspective", "ethic_materialist", "fanatic_materialist"]);
    let preserve = has("fragile") && (!has("bold") || industry_first || review);
    if has("recover") {
        return if has("yard_open") && !strained && has("loss") && !preserve { "repair" } else { "supply" };
    }
    if has("muster") {
        return if !has("yard_open") || strained || has("loss") || preserve { "hold" } else { "prepare" };
    }
    if strained || has("home_contact") || has("multiple_wars")
        || (has("war_attacker") && has("war_defender"))
        || (has("war_leader") && has("war_partner")) { return "guard"; }

    // Count each ethic once, including where fanatic also matches the broad trigger.
    let ethic = |base: &str, fanatic: &str| if has(fanatic) { 2 } else { n(base) };
    let caution = ethic("ethic_pacifist", "fanatic_pacifist").max(n("cautious"));
    let inward = ethic("ethic_xenophobe", "fanatic_xenophobe");
    let outward = ethic("ethic_xenophile", "fanatic_xenophile").max(n("solidarity"));
    let militant = ethic("ethic_militarist", "fanatic_militarist").max(n("bold"));
    let discipline = ethic("ethic_authoritarian", "fanatic_authoritarian");
    let consent = ethic("ethic_egalitarian", "fanatic_egalitarian");
    let faith = ethic("ethic_spiritualist", "fanatic_spiritualist");
    let evidence = ethic("ethic_materialist", "fanatic_materialist");
    let total = any(&["civic_purifier", "civic_swarm", "civic_terminator"]);
    // An outstanding promise precludes a second discretionary push.
    // A home watch or ambiguous evidence leaves only home defense.
    if n("front_free") + n("aid_kept") + n("front_busy") != 1 || has("front_busy") {
        return "guard";
    }
    if has("aid_kept") && (!has("ally_call") || has("loss")) { return "guard"; }
    let defend = n("war_defender") + n("war_subject") + 2*n("civic_perfection")
        + i32::from(review) + inward*i32::from(!total)
        + i32::from(industry_first && !has("front_advantage"))
        + i32::from(has("auth_machine") && has("loss"));
    let guard = 2 + (2*caution + defend).min(6) + 2*n("loss") + n("fragile") + n("thin");
    // Continuity is supported only by an observed arrival or engagement,
    // never by last quarter's recommendation alone. Missing evidence is neutral.
    let relief = if has("ally_call") && !has("thin") && !total {
        let cooperation = 2*outward + consent + n("civic_diplomats") + n("civic_servitor")
            + n("civic_empath") + n("war_partner") + n("war_subject")
            + i32::from(has("auth_democratic") && !review) - inward - n("civic_perfection");
        3 + cooperation.clamp(-2, 6) + n("prior_relief") + n("aid_kept") - 2*n("loss")
    } else { -1 };
    let press = if has("front_free") && has("line_ready") && has("yard_open") && has("front_clear")
        && (has("front_advantage") || (has("bold") && !review))
        && !has("loss") && !has("fragile") && !has("thin") {
        let continuity = has("prior_press") && !review;
        let resolve = if continuity {
            1 + (faith + n("auth_imperial") + n("civic_death_cult") + n("gestalt")).min(2)
        } else { 0 };
        let initiative = n("war_attacker") + n("war_leader") + n("auth_dictatorial")
            + discipline + n("civic_despoilers") + n("civic_warriors") + n("civic_assimilator")
            + i32::from(total) + i32::from(has("auth_hive") && has("war_attacker"));
        2 + (2*militant + initiative).min(6) + resolve + n("front_advantage")
            - evidence*i32::from(!has("front_advantage")) - n("war_partner")
    } else { -1 };
    let ticket = tie_draws(ticket);
    [(guard,ticket[0],"guard"),(relief,ticket[1],"relief"),(press,ticket[2],"press")]
        .into_iter().max().unwrap().2
}

// A confirmed shortfall at a previously underfilled site matters only
// for programmes which use that chain. No stacking per planet or job.
fn staffing_gap(f: &Facts, purpose: &str) -> bool {
    let energy = f.contains("vacant_energy");
    let mineral = f.contains("vacant_minerals");
    let consumer = f.contains("vacant_consumer_goods");
    let food = f.contains("vacant_food");
    let hulls = if f.contains("bio_hulls") { food } else { f.contains("vacant_alloys") };
    match purpose {
        "lab" => energy || consumer,
        "edge" => energy || hulls || (!f.contains("bio_hulls") && mineral),
        "colony" => food || consumer,
        "mega" => hulls || mineral,
        _ => false,
    }
}

// A working production chain can support one new programme. This
// observation never supersedes an existing commitment or a shortfall.
fn productive_axis(f: &Facts) -> Option<&'static str> {
    let has = |s: &str| f.contains(s);
    if has("committed") || has("low") || has("fragile")
        || f.iter().filter(|s| s.starts_with("yield_")).count() != 1 {
        return None;
    }
    if has("yield_minerals") || (has("yield_food") && !has("bio_hulls")) {
        Some("home")
    } else if !has("lab_short") && !staffing_gap(f, "lab") && (has("yield_consumer_goods")
        || (has("yield_energy") && has("surplus"))) {
        Some("lab")
    } else if !has("edge_short") && !staffing_gap(f, "edge")
        && has(if has("bio_hulls") { "yield_food" } else { "yield_alloys" }) {
        Some("edge")
    } else {
        None
    }
}

// Choose one frontier instrument, never a destination or a claim target.
// Inputs report the observing country's costs, plans and earlier attempts.
// A live proposal may be delayed or refused but cannot change purpose.
fn project(f: &Facts, ticket: Ticket) -> Option<&'static str> {
    let n = |k: &str| i32::from(f.contains(k));
    if !f.contains("settle") || f.contains("low") || f.contains("bio_hulls") {
        return None;
    }
    let caution = n("border") + n("fragile") + n("thin");
    // A public claim against us makes a response possible. It supplies
    // at most one extra point. Domestic doctrine and capacity dominate.
    let contest = 1 + 2*n("edge_ethic") + n("edge_intense") + n("edge_authority")
        + n("edge_civic") + n("site_repeat") - 2*n("site_costly")
        - n("site_inward") - n("gap_fleet") - caution;
    let draws = tie_draws(ticket);
    let options = [
        ("colony", 2 + 2*n("site_small") + n("early") + n("site_inward")
            + n("home_civic") - 2*n("site_colony_unclear")),
        ("post", 2 + 2*n("site_minerals") + n("early") + n("edge_ethic") + n("edge_civic")
            - 2*n("site_inward") - caution - 2*n("site_post_unclear")),
        ("mega", 1 + 2*n("late") + n("lab_civic") + n("lab_ethic") + n("site_inward")
            - caution - 2*n("site_mega_unclear")),
        ("claim", contest),
    ];
    options.into_iter().enumerate()
        .filter(|(_, (kind,_))| f.contains(&format!("site_{kind}"))
            && (*kind!="claim" || contest>0 && !f.contains("fragile") && !f.contains("thin")))
        .max_by_key(|(i,(kind,score))| {
            let delay = !f.contains("committed") && staffing_gap(f, kind);
            (*score - 2*i32::from(delay), draws[*i])
        })
        .map(|(_, (kind,_))| kind)
}

// Select one currently open civilian instrument. A weak supplier does
// not discredit a federation, and admitting a resolution is not a vote.
// This returns a category, never a counterpart or an instruction to sign.
fn exchange(f: &Facts, id: Ticket) -> Option<(&'static str,i32)> {
    let n = |k: &str| i32::from(f.contains(k));
    let draw = tie_draws(id);
    let mut options = [None,None];
    if f.contains("trade_firm") {
        let value = n("civic_merchants") + n("trade_mutual") - 2*n("trade_uncertain");
        options[0] = Some((value,draw[0],"firm"));
    }
    if f.contains("trade_pact") {
        let representative = n("auth_democratic") + n("civic_diplomats") + n("ethic_egalitarian");
        let central = n("auth_imperial") + n("auth_dictatorial") + n("ethic_authoritarian");
        let assembly = n("trade_assembly") * representative.min(1);
        let agreement = n("trade_contract") * central.min(1);
        let federation = n("trade_federation") * (n("ethic_xenophile") + n("ethic_pacifist")).min(1);
        options[1] = Some((assembly.max(agreement).max(federation),draw[1],"pact"));
    }
    options.into_iter().flatten().max().map(|(score,_,kind)| (kind, score))
}

// Local, additive opportunity costs. Distinct social axes outrank one
// observation. Missing intelligence never implies safety or weakness.
// Err is an intentional abstention, not a failed delivery. Only the fixed
// labels below can be rendered in a planner receipt.
fn choose(f: &Facts, ticket: Ticket) -> Result<(&'static str, bool), &'static str> {
    let has = |s: &str| f.contains(s);
    let n = |s: &str| i32::from(has(s));
    if has("early") && has("late") || has("open") && has("risk")
        || has("contested") && !has("mixed")
        || has("revised") && (has("mixed") || !(has("open") || has("risk"))) {
        return Err("conflicting_context");
    }
    let mut current = AXES.into_iter().filter(|a| has(&format!("aim_{a}")));
    let incumbent = current.next();
    if current.next().is_some() { return Err("conflicting_aims"); }
    // Do not push an active plan out of its term, even if the new
    // ranking changes. A failed project is reconsidered by the game.
    if has("committed") && (has("stalled") || has("extended") || has("repair_review")) {
        return Err("pending_review");
    }
    let pressure = n("border") + n("gap_fleet") + n("risk") * (1 - n("mixed"));
    let external = exchange(f, ticket);
    let frontier = project(f,ticket);
    let ticket = tie_draws(ticket);
    // The game refuses every new civil bill inside the 12-month horizon.
    // Select only among the earliest viable deficits. Existing useful work
    // wins ties over a pivot to another supply chain.
    if has("low") {
        let options = [
            ("energy", "cover_energy", n("dependent") + n("exchange_civic")),
            ("food", "cover_food", n("bio_hulls") + n("settle")),
            ("minerals", "cover_minerals", n("first_consumer_goods") + n("aim_edge")),
            ("consumer_goods", "cover_consumer_goods", n("aim_lab") + n("lab_civic")),
        ];
        return options.into_iter().enumerate()
            .filter(|(_, (good,_,_))| has(&format!("first_{good}")))
            .max_by_key(|(i,(good,_,score))| (has(&format!("keep_{good}")), *score, ticket[*i]))
            .map(|(_,(_,axis,_))| (axis,false))
            .ok_or("unknown_deficit");
    }
    let mut best = (i32::MIN, 0u16, 0usize);
    let mut goal = None;
    // Sensitivity of the current ranking to the unresolved outlook only.
    // No opponent details are supplied. Keep identical feasibility, tastes
    // and tie draws. Reconsider only when the winning direction changes.
    let evaluate = has("contested") && !has("committed") && !has("fragile")
        && !has("stalled") && !has("repair_review");
    let mut limits: [Option<(i32, u16, usize)>; 2] = [None; 2];
    let supported = productive_axis(f);
    for (index, axis) in AXES.into_iter().enumerate() {
        if has(&format!("{axis}_blocked")) { continue; }
        if has("committed") && incumbent != Some(axis) { continue; }
        let cost = match axis {
            "home" => 2*n("fragile") + 2*n("gap_economy")
                      + n("dependent") + pressure*n("thin"),
            "lab" if has("research") && !has("low") =>
                2*n("gap_technology") + n("surplus") + n("pact") + n("late") - pressure,
            "edge" if has("settle") && !has("low") && (!has("site_review") || frontier.is_some()) =>
                2*n("early") + n("reserve") + n("surplus") - 2*n("fragile") - pressure*(1+n("thin")),
            "exchange" if has("connected") && !has("low") => {
                let Some((_, value)) = external else { continue };
                value + n("open")*(1-n("mixed")) + n("pact") - 2*n("uneasy") - pressure
            }
            _ => continue,
        };
        let continuity = if Some(axis) == incumbent && !has("stalled") { 2 } else { 0 };
        // A missed opportunity says nothing about other countries. Cool down
        // repeated misses only after the existing commitment is released.
        if !has("committed") && has(&format!("{axis}_repeat")) { continue; }
        // One missing prerequisite costs less than a strong cultural
        // preference. Existing commitments may still prepare their inputs.
        let input_cost = if !has("committed") && has(&format!("{axis}_short")) { 2 } else { 0 };
        // Use a single capped cost for inventory and staffing. A new
        // shortage can delay a new plan, never replace a current term.
        let staffing_cost: i32 = if !has("committed") && staffing_gap(f, axis) { 2 } else { 0 };
        // On a documented reversal, suspend only the historical
        // context preference. Active commitments and identity survive.
        let experience = if has("revised") { 0 } else {
            n(&format!("{axis}_prefer")) - n(&format!("{axis}_avoid"))
        };
        let score = cost - input_cost.max(staffing_cost) + continuity - 3*n(&format!("{axis}_miss")) + 3*n(&format!("{axis}_ethic")) + 3*n(&format!("{axis}_civic"))
                         + 2*n(&format!("{axis}_authority"))
                         + n(&format!("{axis}_intense")) + n(&format!("{axis}_temper"))
                         + 2*n(&format!("{axis}_context")) + experience - 2*n(&format!("{axis}_strain"))
                         + 2*n(&format!("{axis}_path"))*(1-n(&format!("{axis}_strain")));
        // Only break exact ties with independent draws already on the request.
        // Do not let yesterday's production make an infeasible choice eligible.
        let rank = (score + i32::from(supported == Some(axis)), ticket[index], index);
        if evaluate && score >= 0 {
            // Marginal changes from the neutral mixed reading above.
            let risk_change = match axis {
                "home" => n("thin"),
                "edge" => -1 - n("thin"),
                _ => -1,
            };
            for (slot, delta) in limits.iter_mut().zip([risk_change, i32::from(axis == "exchange")]) {
                if score + delta >= 0 {
                    let entry = (rank.0 + delta, ticket[index], index);
                    *slot = Some(slot.map_or(entry, |prev| prev.max(entry)));
                }
            }
        }
        if score >= 0 && rank > best { goal = Some(axis); best = rank; }
    }
    let axis = goal.ok_or("no_viable_direction")?;
    let disputed = matches!(limits, [Some((_,_,i)), Some((_,_,j))] if i != j);
    Ok((axis, disputed))
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum LaunchMode { New, Resume, Menu }

// Explorer double-click and the batch file share one Steam locator. Only
// the fixed relative filename is passed through cmd, never a save path.
#[cfg(windows)]
fn desktop() -> Result<(), &'static str> {
    use std::process::Command;
    let exe = env::current_exe().map_err(|_| "cannot locate the Windows package")?;
    let folder = exe.parent().ok_or("missing package directory")?;
    profile::ordinary_dir(folder)?;
    profile::ordinary_file(&folder.join("run-playtest.cmd"))?;
    profile::ordinary_file(&folder.join("SihaiAI.exe"))?;
    let system = std::path::PathBuf::from(env::var_os("SystemRoot").ok_or("missing SystemRoot")?);
    if !system.is_absolute() { return Err("absolute Windows path required"); }
    let result = Command::new(system.join(r"System32\cmd.exe"))
        .current_dir(folder).args(["/d", "/v:off", "/c", r".\run-playtest.cmd", "--menu"])
        .status().map_err(|_| "cannot start Steam game locator")?;
    if result.success() { Ok(()) } else { Err("Sihai ended with a launch or session error") }
}

fn main() -> Result<(), &'static str> {
    let mut args = env::args_os().skip(1);
    let first = args.next();
    if first.as_deref()==Some(std::ffi::OsStr::new("--link-report")) {
        let name=args.next().ok_or("请指定 logs/game.log")?;
        if args.next().is_some() {return Err("只检查一份日志");}
        return link_report::show(std::path::Path::new(&name));
    }
    #[cfg(windows)]
    if let Some(file)=first.as_deref().map(std::path::Path::new).filter(|path|
        path.file_name()==Some(std::ffi::OsStr::new("game.log"))) {
        let answer=if args.next().is_some() {Err("一次只拖入一份日志")} else {link_report::show(file)};
        if let Err(message)=answer {eprintln!("未生成摘要　{message}");}
        eprintln!("仅查看连接记录，没有启动游戏。按回车关闭。");
        let _=std::io::stdin().read_line(&mut String::new());
        return answer;
    }
    #[cfg(windows)]
    if first.is_none() { return desktop(); }
    let mode = match first.as_deref().and_then(|mode| mode.to_str()) {
        Some("--play") => LaunchMode::New,
        Some("--resume") => LaunchMode::Resume,
        #[cfg(windows)]
        Some("--menu") => LaunchMode::Menu,
        #[cfg(all(target_os="macos",target_arch="aarch64"))]
        Some("--local") => LaunchMode::Menu,
        _ => return Err("expected a supported launch mode and package arguments"),
    };
    schedule::start(args,mode)
}

fn compile(rows: Vec<(Ticket,Facts)>, civil_window: bool, nonce: Ticket) -> Result<(String, Proposals), &'static str> {
    let [a,b,c,d] = nonce;
    let size = rows.len();
    // The dated filename alone cannot distinguish two visits to the same
    // month. Consume this player's one-use grant before any AI side effect.
    let mut orders = format!("if = {{ limit = {{ sh_player28 = yes sh_runtime68_match = {{ A = {a} B = {b} C = {c} D = {d} ROWS = {size} }} }}\n sh_runtime40_clear = yes\n");
    let mut plans = Proposals::new();
    let mut questions = BTreeSet::new();
    let mut purposes = Proposals::new();
    let mut skipped = 0usize;
    for (id, facts) in rows {
        let modes = ["civil","war","muster","recover"].into_iter().filter(|m| facts.contains(*m)).count();
        if modes != 1 || (facts.contains("civil") && !civil_window) {
            return Err("ambiguous or off-calendar strategic state");
        }
        if (id[0] < 550) != facts.contains("civil") {
            return Err("wrong request class for ticket");
        }
        let firm = facts.contains("trade_firm");
        if (facts.contains("site_repeat") || facts.contains("site_costly")) && !facts.contains("site_claim")
            || facts.contains("site_claim") && !facts.contains("site_review")
            || facts.contains("site_review") && (!facts.contains("civil") || !facts.contains("settle")
                || facts.contains("bio_hulls")) {
            return Err("inconsistent counterclaim evidence");
        }
        let forum = facts.contains("trade_pact");
        if facts.contains("connected") != (firm || forum)
            || (firm && !facts.contains("auth_corporate"))
            || ((firm || forum) && !facts.contains("civil"))
            || forum != ["trade_assembly","trade_federation","trade_contract"].iter().any(|&k| facts.contains(k))
            || ((facts.contains("trade_mutual") || facts.contains("trade_uncertain")) && !firm)
            || (facts.contains("trade_mutual") && facts.contains("trade_uncertain")) {
            return Err("inconsistent exchange opportunities");
        }
        for good in facts.iter().filter_map(|s| s.strip_prefix("vacant_")) {
            if !facts.contains("civil") || facts.contains(&format!("yield_{good}"))
                || (good == "energy" && facts.contains("surplus")) {
                return Err("conflicting staffing evidence");
            }
        }
        let axis = if facts.contains("civil") {
            match choose(&facts,id) {
                Ok((plan, verify)) => {
                    if verify { questions.insert(id); }
                    if plan == "edge" {
                        if let Some(kind) = project(&facts, id) { purposes.insert(id, kind); }
                    } else if plan == "exchange" {
                        let (kind,_) = exchange(&facts, id).ok_or("missing exchange purpose")?;
                        purposes.insert(id,kind);
                    }
                    plan
                }
                Err(reason) => {
                    let [a,b,c,d] = id;
                    orders.push_str(&format!(" log = \"SIHAI58 PASS {reason} {a} {b} {c} {d}\"\n"));
                    skipped += 1;
                    continue;
                }
            }
        } else { posture(&facts,id) };
        // Record that a selected proposal had measured support. This
        // precedes PLAN and is not an ADVICE, vote or execution receipt.
        if facts.contains("civil") && productive_axis(&facts) == Some(axis) {
            let [a,b,c,d] = id;
            orders.push_str(&format!(" log = \"SIHAI58 SUPPORT {axis} {a} {b} {c} {d}\"\n"));
        }
        plans.insert(id,axis);
    }
    // Emitted by the same player-gated file as the import receipt. This
    // counts intended deliveries, not a vote, a successful order or an
    // instruction to clear an empire's current commitments.
    orders.push_str(&format!(" log = \"SIHAI58 PLAN {} {skipped} {a} {b} {c} {d}\"\n", plans.len()));
    if !plans.is_empty() {
        orders.push_str(" every_country = { limit = { has_country_flag = sh_ticket39 is_ai = yes }\n");
        let mut rows: Vec<_> = plans.iter().map(|(&ticket,&axis)| (ticket,axis)).collect();
        route(&mut orders, &mut rows, &questions, &purposes, 0);
        orders.push_str(" }\n");
    }
    orders.push_str(&format!(" log = \"SIHAI39_IMPORTED {a} {b} {c} {d}\"\n}}\n"));
    Ok((orders,plans))
}

// Split near the median on a coordinate with a real gap. Equal values
// always go to the same child. Bound script nesting even on skewed data.
fn route(out: &mut String, rows: &mut [(Ticket, &'static str)], questions: &BTreeSet<Ticket>, purposes: &Proposals, depth: usize) {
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
                route(out,left,questions,purposes,depth+1);
                out.push_str("}\nelse = {\n");
                route(out,right,questions,purposes,depth+1);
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
        let effect = if axis.starts_with("cover_") { "sh_cover54_accept" } else if AXES.contains(&axis) { "sh_bridge39_accept" } else { "sh_posture42_accept" };
        if let Some(kind) = purposes.get(&id) {
            let verify = if questions.contains(&id) { "yes" } else { "no" };
            if axis == "exchange" {
                out.push_str(&format!("}} sh_exchange67_accept = {{ PURPOSE = {kind} VERIFY = {verify} }} }}\n"));
            } else {
                out.push_str(&format!("}} sh_site63_accept = {{ PROJECT = {kind} VERIFY = {verify} }} }}\n"));
            }
        } else if questions.contains(&id) {
            out.push_str(&format!("}} sh_question62_accept = {{ AXIS = {axis} }} }}\n"));
        } else {
            out.push_str(&format!("}} {effect} = {{ AXIS = {axis} }} }}\n"));
        }
    }
}
