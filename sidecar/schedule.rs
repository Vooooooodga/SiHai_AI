// A fresh profile owns one fixed calendar. A reload or stale batch must
// never cause an old order file to be replaced with a different decision.
use std::{
    ffi::OsString,
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant},
};

type Result<T> = std::result::Result<T, &'static str>;

fn number(arg: Option<OsString>, low: u32, high: u32) -> Result<u32> {
    arg.and_then(|a| a.into_string().ok()?.parse::<u32>().ok())
        .filter(|i| (low..=high).contains(i)).ok_or("missing or invalid schedule argument")
}

// Publish complete files without ever clobbering existing paths. No fallback
// to truncate on filesystems that cannot support this operation.
pub(super) fn publish(dir: &Path, name: &str, data: &str) -> Result<()> {
    super::profile::ordinary_dir(dir)?;
    let temp = dir.join(format!(".{name}.pending"));
    let mut out = OpenOptions::new().write(true).create_new(true).open(&temp)
        .map_err(|_| "cannot reserve new staging file")?;
    out.write_all(data.as_bytes()).and_then(|_| out.sync_all()).map_err(|_| "write failed")?;
    drop(out);
    // A same-directory NTFS hard link exposes the complete, flushed
    // contents in one operation, without rename-over-existing semantics.
    super::profile::ordinary_file(&temp)?;
    fs::hard_link(&temp,dir.join(name)).map_err(|_| "publish failed or target exists")?;
    fs::remove_file(temp).map_err(|_| "cannot remove private staging link")
}

#[derive(Clone, Copy)]
enum EmptyAtShutdown {
    Published(u32,u32),
    NeverPublished(u32,u32),
}

// Session totals survive a campaign reload but never influence a decision.
// Count reports, not empire identities, commands executed or outcomes.
#[derive(Default)]
pub(super) struct SessionCounts {
    pub(super) issued: usize,
    pub(super) ack: usize,
    pub(super) late_windows: usize,
    pub(super) missed_windows: usize,
    pub(super) late_acks: usize,
    // Same OS read, not an estimate from the wall clock or game speed.
    wait_with_ping: usize,
    miss_with_ping: usize,
    export_in_overdue_read: usize,
    pub(super) echoes: usize,
    pub(super) returns: usize,
    pub(super) reconnected: usize,
    holds: usize,
    withheld: usize,
    partial: usize,
    interrupted: usize,
    superseded: usize,
    proposed: usize,
    accepted: usize,
    vetoed: usize,
    imported: usize,
    imported_on_29: usize,
    matched_frames: usize,
    unmatched_frames: usize,
    matched_plans: usize,
    overdue: usize,
    first_ack: Option<String>,
    last_ack: Option<String>,
}

impl SessionCounts {
    // Bind the local summary to actual observations in this game log.
    // Do not record names, paths or details of the empires.
    pub(super) fn confirmed(&mut self, y:u32, m:u32, [a,b,c,d]:super::Ticket) {
        let receipt=format!("{y}.{m:02} {a} {b} {c} {d}");
        self.ack+=1;
        self.first_ack.get_or_insert_with(|| receipt.clone());
        self.last_ack=Some(receipt);
    }
    fn report(&self) -> String {
        format!(concat!("activation_requests={}\nactivation_acks={}\n",
            "planning_pauses={}\nprobe_echoes={}\nprobe_returns={}\nrecovery_acks={}\n",
            "withheld_frames={}\npartial_settlements={}\n",
            "interrupted_quarters={}\nsuperseded_proposals={}\n",
            "proposals={}\naccepted_receipts={}\nveto_receipts={}\nimport_receipts={}\n",
            "verified_row_counts={}\nunverified_row_counts={}\nmatched_plans={}\nexpired_returns={}\n",
            "first_ack={}\nlast_ack={}\n",
            "waiting_on_15={}\nconfirmed_on_20={}\nunconfirmed_on_21={}\n",
            "wait_in_request_read={}\nmiss_in_request_read={}\n",
            "imported_on_29={}\nexport_in_overdue_read={}\n"),
            self.issued,self.ack,self.holds,self.echoes,self.returns,self.reconnected,
            self.withheld,self.partial,self.interrupted,self.superseded,
            self.proposed,self.accepted,self.vetoed,self.imported,
            self.matched_frames,self.unmatched_frames,self.matched_plans,self.overdue,
            self.first_ack.as_deref().unwrap_or("none"),self.last_ack.as_deref().unwrap_or("none"),
            self.late_windows,self.late_acks,self.missed_windows,self.wait_with_ping,self.miss_with_ping,
            self.imported_on_29,self.export_in_overdue_read)
    }
}

pub(super) struct Calendar<'a> {
    pub(super) root: PathBuf,
    // Only this process's currently pending publications can be retired.
    active: Vec<(String,String)>,
    inert: std::collections::HashSet<String>,
    requests: std::collections::BTreeSet<((u32,u32),super::Ticket)>,
    epoch: u32,
    manual: bool,
    due: Option<(u32,u32)>,
    missed_batch: bool,
    // Remains latched across loads. Only a dated return-path proof and
    // the following fresh game request, reset and ACK can reopen planning.
    pub(super) probe_needed: bool,
    pub(super) counts: &'a mut SessionCounts,
    first: u32,
    last: u32,
    current: Option<(u32,u32)>,
    sample_day: Option<u32>,
    withheld: bool,
    reported_rows: Option<usize>,
    expired: bool,
    published: Option<(u32,u32)>,
    drained_empty: Option<(u32,u32)>,
    data: String,
    pending: super::Proposals,
    vetoed: usize,
    accepted: usize,
    // All observed receipts for a batch must belong to a single execution.
    // A missing PLAN does not allow a later read to supply the missing rows.
    import_day: Option<u32>,
    import_started: bool,
    imported: bool,
}

pub(super) fn date(prefix: &str) -> Result<(u32,u32,u32)> {
    let stamp = prefix.split_once("] Log effect,").ok_or("invalid log prefix")?.0
        .rsplit_once('[').ok_or("missing game date")?.1;
    let mut fields = stamp.split('.').map(|n| n.parse::<u32>().map_err(|_| "invalid date"));
    let triple = (fields.next().ok_or("year")??, fields.next().ok_or("month")??,
        fields.next().ok_or("day")??);
    if fields.next().is_some() { return Err("extra date fields"); }
    Ok(triple)
}

fn source_line(prefix:&str,source:&str) -> bool {
    prefix.rsplit_once(source).is_some_and(|(_,line)| {
        line.bytes().all(|b| b.is_ascii_digit()) && line.parse::<u32>().is_ok_and(|n| n>0)
    })
}

fn from_order_file(prefix:&str,year:u32,month:u32) -> bool {
    source_line(prefix,&format!("file: sihai39_{year}_{month}.txt line: "))
}

fn from_start_event(prefix:&str) -> bool {
    source_line(prefix,"] Log effect, file: events/sihai_start.txt line: ")
        || source_line(prefix,r"] Log effect, file: events\sihai_start.txt line: ")
}

impl Calendar<'_> {
    pub(super) fn claim_request(&mut self, slot:(u32,u32), id:super::Ticket) -> Result<()> {
        if !self.requests.insert((slot,id)) { return Err("reused dated activation ticket"); }
        Ok(())
    }
    pub(super) fn send(&mut self, name:String, data:String) -> Result<()> {
        if self.inert.remove(&name) {
            super::profile::ordinary_dir(&self.root)?;
            let path=self.root.join(&name);
            super::profile::ordinary_file(&path)?;
            if fs::read(&path).map_err(|_| "missing retired slot")? != b"log = SIHAI45_RETIRED\n" {
                return Err("unexpected retired slot");
            }
            fs::remove_file(path).map_err(|_| "cannot release retired slot")?;
        }
        publish(&self.root,&name,&data)?;
        self.active.push((name,data));
        Ok(())
    }
    pub(super) fn retire(&mut self) -> Result<()> {
        super::profile::ordinary_dir(&self.root)?;
        for (name,data) in self.active.drain(..) {
            let file=self.root.join(&name);
            super::profile::ordinary_file(&file)?;
            if fs::read(&file).map_err(|_| "cannot inspect pending publication")? != data.as_bytes() {
                return Err("changed publication; refusing to retire");
            }
            // Keep an audit copy. These names can never be executed by
            // commands_at_date. No overwrite and no scan of unrelated files.
            let archive=self.root.join(format!("epoch_{}_{}.used",self.epoch,name));
            fs::hard_link(&file,archive).map_err(|_| "cannot archive old publication")?;
            fs::remove_file(file).map_err(|_| "cannot retire old publication")?;
            // The calendar may replay dates without the engine load callback.
            publish(&self.root,&name,"log = SIHAI45_RETIRED\n")?;
            self.inert.insert(name);
        }
        Ok(())
    }
    // A jump can interrupt a return, not legitimize a malformed export.
    // Keep the consecutive failed-return guard across a forward gap.
    pub(super) fn check_gap(&mut self, lease: &super::heartbeat::Lease) -> Result<()> {
        // The next quarter can still be in the future. A jump should
        // settle only a delivery already authorized on this timeline.
        if let Some(slot) = self.due.filter(|&(y,m)| lease.authorized(y,m)) { self.settle(slot,lease)?; }
        else if self.current.is_some() || self.published.is_some() {
            return Err("quarterly activity without calendar slot");
        }
        Ok(())
    }
    // RESUME and an observed rewind supersede an older timeline. Neither
    // supplies a missing import nor proves a failed delivery.
    pub(super) fn discard_timeline(&mut self, lease:&super::heartbeat::Lease) -> Result<()> {
        if self.current.is_some() { return Err("unfinished quarterly export before load"); }
        if let Some((y,m)) = self.due.filter(|&(y,m)| lease.authorized(y,m)) {
            if self.published != Some((y,m)) || !self.import_started || !self.imported || !self.pending.is_empty() {
                self.counts.interrupted += 1;
                self.counts.superseded += self.pending.len();
                eprintln!("{y}.{m:02} 读档中断了上一时间线的结算，未确认的建议不重发。");
            }
        }
        Ok(())
    }
    pub(super) fn reload(&mut self, forward_gap: bool) -> Result<()> {
        self.retire()?;
        self.epoch=self.epoch.checked_add(1).ok_or("too many loads")?;
        eprintln!("重新同步第 {} 次，已丢弃 {} 条未确认的旧建议。",self.epoch,self.pending.len());
        self.current=None;
        self.sample_day=None;
        self.withheld=false;
        self.reported_rows=None;
        self.expired=false;
        self.published=None;
        self.drained_empty=None;
        self.due=None;
        self.manual=false;
        if !forward_gap { self.missed_batch=false; }
        self.import_day=None;
        self.import_started=false;
        self.imported=false;
        self.pending.clear();
        self.data.clear();
        self.accepted=0;
        self.vetoed=0;
        Ok(())
    }
    pub(super) fn take_manual(&mut self)->bool { std::mem::take(&mut self.manual) }
    pub(super) fn close_unconfirmed(&mut self, year:u32, month:u32) -> Result<()> {
        if self.current.is_some() || self.published.is_some() || self.withheld || self.sample_day.is_some() {
            return Err("unconfirmed request after quarterly export");
        }
        self.retire()?;
        self.send(format!("sihai39_{year}_{month}.txt"), "log = SIHAI69_IDLE\n".into())
    }

    // Called only for a new, validated day-2 challenge. A closed batch
    // cannot be retried, even when the old country no longer exists.
    pub(super) fn advance(&mut self, now:(u32,u32), lease:&super::heartbeat::Lease) -> Result<bool> {
        self.retire()?;
        let slot = *self.due.get_or_insert(lease.first_quarter()?);
        if now <= slot { return Ok(false); }
        let partial = self.settle(slot,lease)?;
        self.due = Some(if slot.1==11 { (slot.0+1,2) } else { (slot.0,slot.1+3) });
        self.withheld = false;
        self.sample_day = None;
        self.reported_rows = None;
        self.expired = false;
        self.pending.clear();
        self.published = None;
        self.import_day = None;
        self.import_started = false;
        self.imported = false;
        self.accepted = 0;
        self.vetoed = 0;
        self.data.clear();
        Ok(partial)
    }

    // Close the same obligation whether the next request arrived on time
    // or triggered a forward re-anchor. Only the caller retires files.
    fn settle(&mut self, slot:(u32,u32), lease:&super::heartbeat::Lease) -> Result<bool> {
        if self.current.is_some() { return Err("unfinished quarterly export"); }
        // A missing monthly handshake cannot also be a lost authorized
        // quarterly delivery. Warn but neither clear nor increment the
        // consecutive-return counter. An acknowledged missing frame counts.
        if !lease.authorized(slot.0,slot.1) {
            if self.published.is_some() || self.import_started || self.imported || !self.pending.is_empty()
                || self.drained_empty.is_some() || self.accepted != 0 || self.vetoed != 0 {
                return Err("quarterly activity without matching activation");
            }
            eprintln!("{}.{:02} 本季度未连接，不下发建议。",slot.0,slot.1);
            return Ok(true);
        }
        let missing = self.published != Some(slot) || !self.imported;
        // An import marker may survive a missing PLAN log. It proves the
        // channel was live but does not establish the intended row count.
        let partial = missing || !self.import_started || !self.pending.is_empty();
        if partial {
            eprintln!("{}.{:02} 回执不完整，采纳 {}，否决 {}，未确认 {}，{}。本轮不重发。",
                slot.0,slot.1,self.accepted,self.vetoed,self.pending.len(),if self.imported { "已导入" } else { "未确认导入" });
            self.counts.partial += 1;
        } else {
            self.finish()?;
        }
        // A single disappearing recipient is local. Repeated disappearance
        // of the entire return path means the bridge is not functioning.
        // A tagged import is positive channel evidence even if the sole
        // recipient disappeared. Individual receipts likewise establish
        // partial delivery, without upgrading this batch to a success.
        let all_lost = missing && self.accepted+self.vetoed==0;
        if self.missed_batch && all_lost {
            self.probe_needed = true;
            self.counts.holds += 1;
            eprintln!("连续两个季度未能确认返回通道，暂停四海规划。将自动检查连接，不重发旧建议。");
        }
        self.missed_batch = all_lost;
        Ok(partial)
    }

    fn finish(&self) -> Result<()> {
        if let Some((year,month)) = self.published {
            eprintln!("{year}.{month:02} 采纳 {}，否决 {}，未确认 {}，{}。",
                self.accepted,self.vetoed,self.pending.len(),if self.imported { "已导入" } else { "未确认导入" });
            if !self.import_started || !self.imported || !self.pending.is_empty() {
                return Err("unconfirmed return; no retry");
            }
        }
        Ok(())
    }

    // An export without even one country row has no decisions to lose.
    // This classification is provisional until the launcher verifies exit.
    fn at_eof(&self, lease: &super::heartbeat::Lease) -> Result<Option<EmptyAtShutdown>> {
        eprintln!("此前回执不完整的季度数为 {}，读档中断的季度数为 {}。",self.counts.partial,self.counts.interrupted);
        if self.probe_needed { return Err("return path still unconfirmed at shutdown"); }
        lease.finish()?;
        if self.current.is_some() { return Err("unfinished quarterly export"); }
        if self.expired { return Err("return deadline passed without consumption"); }
        if let Some((year,month)) = self.due.filter(|&(y,m)| lease.authorized(y,m)) {
            // A quarterly ACK requires a complete frame, even with no countries.
            let slot = Some((year,month));
            if self.published != slot && self.drained_empty != slot {
                return Err("missing quarterly export after activation receipt");
            }
            // PLAN is written by the return file on day 28 or 29. Once seen,
            // even a zero-row batch still owes the matching import receipt.
            if !self.import_started && !self.imported && self.pending.is_empty() && self.accepted == 0 && self.vetoed == 0
                && self.reported_rows == Some(0)
                && super::decode(&self.data)?.is_empty() {
                if self.published == slot && self.drained_empty.is_none() {
                    return Ok(Some(EmptyAtShutdown::Published(year,month)));
                }
                if self.drained_empty == slot && self.published.is_none() {
                    return Ok(Some(EmptyAtShutdown::NeverPublished(year,month)));
                }
            }
        }
        if self.drained_empty.is_some() { return Err("inconsistent final export"); }
        self.finish()?;
        Ok(None)
    }

    fn record_delivery(&mut self, year:u32, month:u32, day:u32, lease:&super::heartbeat::Lease) -> Result<()> {
        let slot = Some((year,month));
        if !matches!(day,28|29) || self.due!=slot || self.published!=slot
            || !lease.authorized(year,month) || self.expired || self.imported {
            return Err("unexpected quarterly delivery");
        }
        if *self.import_day.get_or_insert(day)!=day {
            return Err("receipts from different delivery days");
        }
        Ok(())
    }

    fn line(&mut self, line: &str, lease: &super::heartbeat::Lease, runtime: &mut super::runtime::Runtime, closing: bool) -> Result<()> {
        if let Some((prefix,record)) = line.split_once(". SIHAI68 ") {
            let (y,m,d) = date(prefix)?;
            let slot = Some((y,m));
            if self.due!=slot || !matches!(m,2|5|8|11) || self.expired {
                return Err("unexpected quarter evidence");
            }
            let (action,fields) = record.split_once(' ').ok_or("missing quarter evidence")?;
            let (size,fields) = match action {
                "SIZE" if self.sample_day==Some(d) && self.current==slot && self.reported_rows.is_none()
                    && prefix.contains("] Log effect, common/scripted_effects/sihai_bridge.txt:")
                    && prefix.ends_with(&format!("file: sihai40_{y}_{m}.txt line: 1")) => {
                    let (n,fields)=fields.split_once(' ').ok_or("missing sample count")?;
                    let (whole,decimals)=n.split_once('.').unwrap_or((n,""));
                    if !whole.bytes().all(|b| b.is_ascii_digit()) || !decimals.bytes().all(|b| b==b'0') {
                        return Err("invalid sample count");
                    }
                    let size=whole.parse::<usize>().ok().filter(|v| *v<=512).ok_or("sample count out of range")?;
                    (Some(size),fields)
                }
                "OVERDUE" if d==30 && self.current.is_none() && self.import_day.is_none()
                    && self.accepted+self.vetoed==0
                    && prefix.contains("] Log effect, common/scripted_effects/sihai_runtime.txt:")
                    && prefix.ends_with("file:  line: 1") => (None,fields),
                _ => return Err("invalid quarter evidence source or order"),
            };
            let id=super::ticket(fields)?;
            if !(lease.authorized(y,m) && lease.last_ack==Some(id) || lease.awaiting(y,m,id)) {
                return Err("unmatched quarter evidence");
            }
            if let Some(n)=size {
                self.reported_rows=Some(n);
            } else {
                self.expired=true;
                self.counts.overdue+=1;
                eprintln!("{y}.{m:02}.30 游戏未在 28 日或 29 日接收本批建议，本轮已过期，不重发。");
            }
            return Ok(());
        }
        if self.expired && (line.contains(". SIHAI39 ") || line.contains(". SIHAI39_IMPORTED ")
            || line.contains(". SIHAI58 PLAN ")) {
            return Err("late records after return expiry");
        }
        if let Some((prefix,fields)) = line.split_once(". SIHAI58 PLAN ") {
            let (year,month,day) = date(prefix)?;
            if self.import_started || self.accepted!=0 || self.vetoed!=0
                || !prefix.contains(&format!("] Log effect, file: sihai39_{year}_{month}.txt line: "))
                || !from_order_file(prefix,year,month) {
                return Err("unexpected import plan");
            }
            let mut plan = fields.splitn(3,' ');
            let proposed = plan.next().and_then(|n| n.parse::<usize>().ok());
            let skipped = plan.next().and_then(|n| n.parse::<usize>().ok());
            let nonce = super::ticket(plan.next().ok_or("missing plan challenge")?)?;
            // The published frame was already decoded and validated. Count
            // its row boundaries without re-running the planner or parser.
            if Some(nonce)!=lease.last_ack || proposed!=Some(self.pending.len())
                || skipped.and_then(|n| n.checked_add(self.pending.len()))!=self.reported_rows {
                return Err("mismatched import plan");
            }
            self.record_delivery(year,month,day,lease)?;
            self.import_started = true;
            self.counts.matched_plans += 1;
            return Ok(());
        }
        if let Some((prefix,fields)) = line.split_once(". SIHAI39_IMPORTED ") {
            if Some(super::ticket(fields)?) != lease.last_ack {
                return Err("unmatched import challenge");
            }
            let (year,month,day) = date(prefix)?;
            if !prefix.contains(&format!("] Log effect, file: sihai39_{year}_{month}.txt line: "))
                || !from_order_file(prefix,year,month) {
                return Err("unexpected import receipt");
            }
            self.record_delivery(year,month,day,lease)?;
            self.imported = true;
            self.counts.imported += 1;
            if day==29 {
                self.counts.imported_on_29+=1;
                eprintln!("{year}.{month:02}.29 补读已收到导入标记，仍需核对各帝国的回执。");
            }
            if !closing { self.retire()?; }
            if !self.pending.is_empty() {
                eprintln!("{year}.{month:02} 有 {} 个帝国未确认，本轮不重发。",self.pending.len());
            }
            return Ok(());
        }
        let Some((prefix,token)) = line.split_once(". SIHAI39 ") else { return Ok(()) };
        if !prefix.contains("] Log effect, common/scripted_effects/sihai_bridge.txt:") {
            // Dropping an unexpected row could make a frame appear empty.
            return Err("unexpected bridge source");
        }
        let (year,month,day) = date(prefix)?;
        if token.starts_with("ADVICE ") || token.starts_with("VETO ") {
            if !from_order_file(prefix,year,month) {
                return Err("unexpected advice receipt");
            }
            let mut parts = token.splitn(3,' ');
            let verdict = parts.next().ok_or("missing verdict")?;
            let axis = parts.next().ok_or("missing axis")?;
            let id = super::ticket(parts.next().ok_or("missing receipt ticket")?)?;
            if self.pending.get(&id).copied() != Some(axis) {
                return Err("duplicate, unknown or mismatched receipt");
            }
            self.record_delivery(year,month,day,lease)?;
            self.pending.remove(&id);
            if verdict == "VETO" { self.vetoed += 1; self.counts.vetoed += 1; }
            else { self.accepted += 1; self.counts.accepted += 1; }
            return Ok(());
        }
        if !lease.same_export_day(year,month,day) || !matches!(month,2|5|8|11) || !(self.first..=self.last).contains(&year) {
            return Err("off-calendar batch");
        }
        let token = if let Some((marker, fields)) = token.split_once(' ')
            .filter(|(marker,_)| matches!(*marker,"BEGIN"|"END")) {
            let id = super::ticket(fields)?;
            if lease.awaiting(year,month,id) {
                // A dated export can survive the loss of the ACK line. It
                // must never substitute for the missing authorization.
                if marker=="BEGIN" && self.current.is_none() && !self.withheld {
                    self.withheld = true;
                } else if marker!="END" || !self.withheld {
                    return Err("unexpected unconfirmed frame boundary");
                }
            } else if Some(id) != lease.last_ack || self.withheld {
                return Err("unmatched export challenge");
            }
            marker
        } else if matches!(token,"BEGIN"|"END") { return Err("untagged export"); }
        else { token };
        if self.reported_rows.is_some() && token!="END" { return Err("record after final sample count"); }
        if !prefix.ends_with(&format!("file: sihai40_{year}_{month}.txt line: 1")) {
            return Err("unexpected export file");
        }
        if token == "BEGIN" {
            if (!lease.authorized(year,month) && !self.withheld) || self.current.is_some()
                || self.published.is_some() || self.drained_empty.is_some() || self.due!=Some((year,month)) {
                return Err("nested, repeated or off-calendar frame");
            }
            self.current = Some((year,month));
            self.sample_day = Some(day);
            self.data.clear();
        }
        if self.current != Some((year,month)) || self.sample_day!=Some(day) { return Err("missing begin"); }
        self.data.push_str(prefix);
        self.data.push_str(". SIHAI39 ");
        self.data.push_str(token);
        self.data.push('\n');
        if self.data.len() > 8*1024*1024 { return Err("oversized frame"); }
        if token == "END" {
            let rows = super::decode(&self.data)?;
            if self.reported_rows!=Some(rows.len()) {
                // Missing a whole ROW..DONE pair can otherwise look like
                // an honest empty export. Never dispatch a partial snapshot.
                self.counts.unmatched_frames+=1;
                if closing { return Err("unverified country count at shutdown"); }
                if !runtime.ready()? { return Err("plugin unavailable during incomplete export"); }
                self.send(format!("sihai39_{year}_{month}.txt"),"log = SIHAI68_HELD\n".into())?;
                self.counts.withheld+=1;
                self.withheld=true;
                self.current=None;
                self.data.clear();
                eprintln!("{year}.{month:02} 无法核对本季度的帝国数量，本轮不下发建议。");
                return Ok(());
            }
            self.counts.matched_frames += 1;
            if self.withheld {
                // Validate the same frame boundaries, identifiers and facts.
                // Never compile a single proposal or credit an import.
                let rows = rows.len();
                if closing { return Err("unconfirmed export at shutdown"); }
                if !runtime.ready()? { return Err("plugin unavailable during withheld export"); }
                self.send(format!("sihai39_{year}_{month}.txt"),"log = SIHAI65_HELD\n".into())?;
                self.counts.withheld += 1;
                self.current = None;
                self.data.clear();
                eprintln!("{year}.{month:02} 缺少当月确认，本批 {rows} 条记录不作决策。");
                return Ok(());
            }
            // Drain only. Do not compile, publish or query the exited game.
            // A row without a proposal is still a nonempty export.
            if closing {
                if !lease.authorized(year,month) || self.due != self.current {
                    return Err("unauthorized final export");
                }
                if !rows.is_empty() {
                    return Err("nonempty quarterly export at exit; not published");
                }
                self.drained_empty = self.current.take();
                return Ok(());
            }
            let nonce = lease.last_ack.ok_or("no import nonce")?;
            let (orders,plans) = super::compile(rows, month == 11, nonce)?;
            let count = plans.len();
            if !runtime.ready()? { return Err("plugin disappeared before quarterly delivery"); }
            self.send(format!("sihai39_{year}_{month}.txt"),orders)?;
            self.counts.proposed += count;
            self.current = None;
            self.published = Some((year,month));
            self.pending = plans;
            self.vetoed = 0;
            self.accepted = 0;
            self.imported = false;
            eprintln!("{year}.{month:02} 已提交 {count} 条建议，等待游戏确认。");
        }
        Ok(())
    }
}

pub(super) fn start(mut args: impl Iterator<Item=OsString>, mode: crate::LaunchMode) -> Result<()> {
    let source = PathBuf::from(args.next().ok_or("source required")?);
    let root = PathBuf::from(args.next().ok_or("new absolute profile path required")?);
    let entry = PathBuf::from(args.next().ok_or("protected entry required")?);
    let first = number(args.next(),1,99000)?;
    let years = number(args.next(),1,500)?;
    let last = first + years - 1;
    let seconds = number(args.next(),1,86400)?;
    if args.next().is_some() || !root.is_absolute() || root.file_name().is_none() {
        return Err("expected SOURCE NEW_PROFILE PROTECTED_ENTRY FIRST_YEAR YEARS TIMEOUT_SECONDS");
    }
    super::profile::preflight(&source,&root)?;
    #[cfg(target_os="macos")]
    if mode==crate::LaunchMode::Menu &&
        (root.parent()!=Some(source.as_path()) || !root.file_name().and_then(|s|s.to_str())
            .is_some_and(|s|s.starts_with("SihaiSession.") && s.ends_with(".user"))) {
        return Err("expected a new Mac playtest session inside the package");
    }
    fs::create_dir(&root).map_err(|_| "profile must be new")?;
    #[cfg(not(windows))]
    let root = root.canonicalize().map_err(|_| "profile path")?;
    super::profile::prepare(&source,&root)?;
    if mode == crate::LaunchMode::Resume {
        if root.parent()!=Some(source.as_path()) { return Err("expected profile directly under package"); }
        super::profile::stage_save(&source.join("import/continue.sav"),&root)?;
        eprintln!("请选择“载入游戏”，打开单机非铁人存档副本。");
    }
    let mut commands = String::new();
    for year in first..=last {
        for month in 1..=12 {
            commands.push_str(&format!("{year}.{month:02}.02 = \"effect sh_runtime40_ping = yes\"\n"));
            commands.push_str(&format!("{year}.{month:02}.14 = \"effect_file sihai40_{year}_{month}.txt\"\n"));
            // Re-read the SAME file. The game consumes its wait marker
            // at most once. No second planner or order file.
            commands.push_str(&format!("{year}.{month:02}.15 = \"effect sh_runtime69_wait = yes\"\n"));
            commands.push_str(&format!("{year}.{month:02}.20 = \"effect_file sihai40_{year}_{month}.txt\"\n"));
            commands.push_str(&format!("{year}.{month:02}.21 = \"effect sh_runtime69_close = yes\"\n"));
            if matches!(month,2|5|8|11) {
                // Both reads use one publication. A successful read consumes
                // the game's return permission before the first AI action.
                commands.push_str(&format!("{year}.{month:02}.28 = \"effect_file sihai39_{year}_{month}.txt\"\n"));
                commands.push_str(&format!("{year}.{month:02}.29 = \"effect_file sihai39_{year}_{month}.txt\"\n"));
                commands.push_str(&format!("{year}.{month:02}.30 = \"effect sh_runtime68_expire = yes\"\n"));
            }
        }
    }
    publish(&root,"commands_at_date.txt",&commands)?;
    // Attach only after the private profile is complete. The guard also
    // covers an early return from launch; keep it alive while the game runs.
    if mode == crate::LaunchMode::Menu {
        eprintln!("四海 AI {} · 简体中文",super::profile::VERSION);
        eprintln!("游戏路径　{}",entry.display());
        eprintln!("本次配置　{}",root.display());
        eprintln!("请在主菜单选择“新游戏”或“载入游戏”。");
        #[cfg(windows)]
        eprintln!("游戏使用本地原档，覆盖或删除会直接生效。请保持此窗口开启。");
        #[cfg(target_os="macos")]
        eprintln!("只使用本试玩目录的 SihaiCampaigns 存档。请手动保存并保持此窗口开启。");
    }
    let saves = if mode == crate::LaunchMode::Menu {
        Some(super::profile::menu_saves(&root)?)
    } else { None };
    let mut runtime = super::runtime::Runtime::launch(&entry,&root)?;
    let mut counts = SessionCounts::default();
    let result = watch(root.clone(),first,last,seconds,mode,&mut runtime,&mut counts);
    if let Err(reason) = result {
        match reason {
            "no campaign anchor before exit" => eprintln!("未观察到开局或读档，无法确认四海在游戏内启用。"),
            "no activation receipt on current timeline" => eprintln!("本次开局或读档后未收到连接确认，之前的确认不计入本次。"),
            "last activation unconfirmed" | "unprocessed activation request at exit" => eprintln!("退出时本月连接尚未确认。"),
            "return path still unconfirmed at shutdown" => eprintln!("退出时通道检查尚未完成，未确认恢复。"),
            "unconfirmed return; no retry" => eprintln!("退出时本季度回执不完整，未确认的建议不重发。"),
            "return deadline passed without consumption" => eprintln!("游戏已过本季度接收日，尚未确认导入，本轮不重发。"),
            "missing quarterly export after activation receipt" | "unfinished quarterly export" => eprintln!("缺少完整的季度记录，无法确认本批结果。"),
            _ => {}
        }
        eprintln!("四海已停止规划，不会自动重启。诊断信息　{reason}");
        if matches!(runtime.exited(), Ok(false)) { eprintln!("若游戏仍在运行，请从游戏菜单退出。"); }
    }
    let exit = runtime.wait();
    let detached = if let Some(saves) = saves { saves.detach() } else { Ok(()) };
    if let Err(reason) = exit { eprintln!("未能确认多线程插件正常退出。诊断信息　{reason}"); }
    if let Err(reason) = &detached { eprintln!("未能解除存档目录关联，请保留会话文件夹。诊断信息　{reason}"); }
    // The launcher may close its terminal on success. Preserve both outcomes
    // separately and never interpret a missing import as a positive receipt.
    let planning = match result {
        Err(reason) => format!("failed: {reason}"),
        Ok(Some(EmptyAtShutdown::Published(year,month))) => format!("{year}.{month:02}: empty export at shutdown, import unconfirmed; no country rows or orders, no replay"),
        Ok(Some(EmptyAtShutdown::NeverPublished(year,month))) => format!("{year}.{month:02}: empty export during final drain, never published; no country rows, no import confirmation, no replay"),
        Ok(None) => "ended; check session log for earlier partial batches".into(),
    };
    let shutdown = match exit {
        Ok(_) => "game exit verified".to_owned(),
        Err(reason) => format!("failed: {reason}"),
    };
    let entry = match mode {
        crate::LaunchMode::Menu => if cfg!(target_os="macos") { "mac-playtest" } else { "menu" },
        crate::LaunchMode::New => "isolated-new",
        crate::LaunchMode::Resume => "isolated-resume",
    };
    let plugin = exit.unwrap_or("unverified");
    let mut summary = format!("shutdown={shutdown}\nplanning={planning}\nversion={}\nentry={entry}\nplugin={plugin}\n", super::profile::VERSION);
    summary.push_str(&counts.report());
    eprintln!("15 日仍在等确认 {} 次，20 日确认 {} 次，21 日仍未确认 {} 次。",
        counts.late_windows,counts.late_acks,counts.missed_windows);
    if counts.wait_with_ping+counts.miss_with_ping>0 {
        eprintln!("读到月初请求时，同一批日志已包含 15 日等待记录 {} 次、21 日未确认记录 {} 次。",
            counts.wait_with_ping,counts.miss_with_ping);
    }
    eprintln!("29 日收到季度导入标记 {} 次，30 日接收许可过期 {} 次。",
        counts.imported_on_29,counts.overdue);
    if counts.export_in_overdue_read>0 {
        eprintln!("读到季度数据末尾时，同一次读取已包含该批过期记录 {} 次。",counts.export_in_overdue_read);
    }
    eprintln!("本次收到 {} 次连接确认，提交 {} 条建议，采纳 {}，否决 {}。",
        counts.ack,counts.proposed,counts.accepted,counts.vetoed);
    if mode == crate::LaunchMode::Menu {
        match &detached {
            Ok(()) => summary.push_str("menu_saves=detached\n"),
            Err(reason) => summary.push_str(&format!("menu_saves=detach failed: {reason}\n")),
        }
    }
    // Machine-readable fields stay in the session report, independent of
    // player-facing messages and of the game process's own exit status.
    match result {
        Ok(Some(EmptyAtShutdown::Published(y,m))) => eprintln!("{y}.{m:02} 已提交空批次，退出时未收到导入确认。"),
        Ok(Some(EmptyAtShutdown::NeverPublished(y,m))) => eprintln!("{y}.{m:02} 退出时才读到空批次，未提交，未收到导入确认。"),
        _ => {}
    }
    if mode == crate::LaunchMode::Menu && detached.is_ok() {
        eprintln!("已解除本次存档目录关联。");
    }
    let saved = publish(&root,"sihai-session.txt",&summary);
    if let Err(reason) = saved { eprintln!("本次记录未能保存。诊断信息　{reason}"); }
    exit?;
    result?;
    detached?;
    saved
}

fn final_log_end(file: &File, offset: u64) -> Result<u64> {
    let end = file.metadata().map_err(|_| "cannot inspect final log")?.len();
    if end < offset || end-offset > 8*1024*1024 { return Err("invalid final log length"); }
    Ok(end)
}

fn watch(root: PathBuf,first:u32,last:u32,seconds:u32,mode:crate::LaunchMode,
         runtime:&mut super::runtime::Runtime,counts:&mut SessionCounts) -> Result<Option<EmptyAtShutdown>> {
    let mut lease = super::heartbeat::Lease::default();
    // Menu must see the engine's START or RESUME. A January heartbeat by
    // itself is not evidence that the player chose a new campaign.
    if mode == crate::LaunchMode::New { lease.start((first,1))?; }
    let mut state = Calendar {root,first,last,active:Vec::new(),inert:Default::default(),requests:Default::default(),epoch:0,manual:false,due:None,missed_batch:false,counts,current:None,published:None,data:String::new(),
        probe_needed:false,withheld:false,sample_day:None,reported_rows:None,expired:false,drained_empty:None,pending:super::Proposals::new(),vetoed:0,accepted:0,import_day:None,import_started:false,imported:false};
    let path = state.root.join("logs/game.log");
    let deadline = Instant::now()+Duration::from_secs(u64::from(seconds));
    let mut input: Option<File> = None;
    let mut offset = 0u64;
    let mut buf = [0u8;65536];
    let mut partial = Vec::new();
    let mut checked = false;
    let mut saw_start = false;
    let mut poll = Instant::now();
    let mut closing_at = None;
    while Instant::now() < deadline {
        if closing_at.is_none() && Instant::now() >= poll {
            if runtime.exited()? {
                closing_at = Some(final_log_end(input.as_ref().ok_or("exit before log opened")?,offset)?);
            } else if !checked { checked = runtime.ready()?; }
            poll = Instant::now()+Duration::from_secs(1);
        }
        if input.is_none() {
            #[cfg(windows)]
            {
                super::profile::ordinary_dir(&state.root)?;
                let parent = state.root.join("logs");
                match parent.symlink_metadata() {
                    Err(e) if e.kind()==std::io::ErrorKind::NotFound => {
                        thread::sleep(Duration::from_millis(150));
                        continue;
                    }
                    _ => super::profile::ordinary_dir(&parent)?,
                }
            }
            match path.symlink_metadata() {
                Ok(meta) if meta.is_file() => {
                    super::profile::ordinary_file(&path)?;
                    let mut options = OpenOptions::new();
                    options.read(true);
                    #[cfg(windows)]
                    {
                        use std::os::windows::fs::OpenOptionsExt;
                        options.custom_flags(0x00200000).share_mode(3);
                    }
                    let log = options.open(&path).map_err(|_| "cannot open session log")?;
                    #[cfg(windows)]
                    {
                        use std::os::windows::fs::MetadataExt;
                        if log.metadata().map_err(|_| "unknown session log")?.file_attributes() & 0x400 != 0 {
                            return Err("redirected session log");
                        }
                    }
                    input = Some(log);
                }
                Err(e) if e.kind()==std::io::ErrorKind::NotFound => {
                    thread::sleep(Duration::from_millis(150));
                    continue;
                }
                _ => return Err("expected a regular isolated log"),
            }
        }
        let file = input.as_mut().ok_or("no file")?;
        let size = file.metadata().map_err(|_| "session log status")?.len();
        if size < offset { return Err("log truncated"); }
        if let Some(end) = closing_at {
            if end != size { return Err("log changed during final drain"); }
            if offset == end {
                if !partial.is_empty() { return Err("incomplete final log line"); }
                return state.at_eof(&lease);
            }
        }
        let n = file.read(&mut buf).map_err(|_| "read failed")?;
        if closing_at.is_some_and(|end| n == 0 || offset + n as u64 > end) {
            return Err("inconsistent final log read");
        }
        if n==0 { thread::sleep(Duration::from_millis(100)); continue; }
        offset += n as u64;
        // An observation after the deadline in the same read as the PING
        // means this process could not have answered that PING in time.
        // Count only validated protocol records. Do not infer the cause.
        let mut request_in_read=false;
        let mut export_in_read=None;
        for &byte in &buf[..n] {
            if byte==b'\n' {
                if let Ok(line) = std::str::from_utf8(&partial) {
                    let record = line.trim_end_matches('\r');
                    #[cfg(windows)]
                    let normalized;
                    #[cfg(windows)]
                    let record = if record.contains("] Log effect, common\\scripted_effects\\") {
                        normalized = record.replacen("common\\scripted_effects\\","common/scripted_effects/",1);
                        normalized.as_str()
                    } else { record };
                    let message=record;
                    // The process can finish between the one-second polls.
                    // Recheck without blocking before an END can publish, and
                    // drain the rest of this very buffer under the same rules.
                    // Do not reinterpret any runtime.ready() error as an exit.
                    let timeline = message.ends_with(". SIHAI43 RESUME") || message.ends_with(". SIHAI45 RESYNC")
                        || message.contains(". SIHAI START ");
                    let control = timeline || message.contains(". SIHAI40 ") || message.contains(". SIHAI69 ")
                        || message.contains(". SIHAI39_IMPORTED ") || message.contains(". SIHAI65 RETURN ");
                    if closing_at.is_none() && (control && runtime.exited()?
                        || (message.contains(". SIHAI39 END ") || message.contains(". SIHAI65 PROBE ")) && runtime.exited()?) {
                        closing_at = Some(final_log_end(file,offset)?);
                    }
                    let closing = closing_at.is_some();
                    if closing && timeline {
                        return Err("timeline change during shutdown");
                    }
                    if let Some(prefix) = message.strip_suffix(". SIHAI43 RESUME") {
                        if !from_start_event(prefix) { return Err("unexpected load source"); }
                        let (y,m,d)=date(prefix)?;
                        // A new-game-only session must have actually run
                        // before accepting a subsequent in-process load.
                        // A recovery attempt has its own unconfirmed Lease.
                        // The pause can only originate after two previously
                        // acknowledged quarters. It survives this load.
                        let first_load = !lease.established() && !state.probe_needed;
                        if (mode == crate::LaunchMode::New && first_load) || !(first..=last).contains(&y) || !(1..=12).contains(&m)
                            || !(1..=30).contains(&d) { return Err("unexpected load or invalid date"); }
                        let next = if d<2 { (y,m) } else if m==12 { (y+1,1) } else { (y,m+1) };
                        if next.0>last { return Err("no complete activation window remains"); }
                        state.discard_timeline(&lease)?;
                        state.reload(false)?;
                        lease = super::heartbeat::Lease::default();
                        lease.start(next)?;
                        // Scheduled imports from before the load have no matching export.
                        // Pre-fill only those orphan reads with harmless log entries.
                        if d>=2 && d<20 {
                            state.send(format!("sihai40_{y}_{m}.txt"),"log = SIHAI43_SKIP_OLD_PING\n".into())?;
                        }
                        if d>=2 && d<29 && matches!(m,2|5|8|11) {
                            state.send(format!("sihai39_{y}_{m}.txt"),"log = SIHAI43_SKIP_OLD_BATCH\n".into())?;
                        }
                        eprintln!("已读档至 {y}.{m}.{d}，下一次确认在 {} 年 {} 月。",next.0,next.1);
                    }
                    if let Some((prefix,body)) = message.split_once(". SIHAI START ") {
                        if !from_start_event(prefix) || body != format!("{} single player",super::profile::VERSION)
                            || date(prefix)? != (first,1,1) || saw_start || !state.requests.is_empty() {
                            return Err("unexpected new campaign source, version or date");
                        }
                        saw_start = true;
                        match mode {
                            crate::LaunchMode::Resume => return Err("expected a loaded campaign, not a new game"),
                            crate::LaunchMode::New => {}
                            crate::LaunchMode::Menu => {
                                // Unlike RESUME, a stale START cannot replace an active lease.
                                lease.start((first,1))?;
                                eprintln!("已进入新游戏 {first}.1.1，等待四海运行确认。");
                            }
                        }
                    }
                    if message.ends_with(". SIHAI45 RESYNC") && message.contains("sihai_inbox.txt line:") {
                        let (y,m,d)=date(message)?;
                        if !(first..=last).contains(&y) || !(1..=12).contains(&m) || !(1..=30).contains(&d) {
                            return Err("invalid resync date");
                        }
                        state.manual=true;
                        eprintln!("{y}.{m}.{d} 收到手动重连请求，等待下一次月度确认。");
                    }
                    if state.withheld && message.contains(". SIHAI40 ACK ") {
                        return Err("activation receipt after withheld export");
                    }
                    lease.line(record,&mut state,first,last,runtime,closing)?;
                    let publication_before=state.published;
                    let expired_before=state.expired;
                    state.line(record,&lease,runtime,closing)?;
                    if timeline || record.contains(". SIHAI40 PING ") {
                        request_in_read=false;
                        export_in_read=None;
                    }
                    // Observe the validated state transitions, not arbitrary
                    // log text. A withheld or drained END cannot count here.
                    if !closing && publication_before.is_none() && state.published.is_some() {
                        export_in_read=Some((state.epoch,state.published));
                    }
                    if !closing && !expired_before && state.expired
                        && export_in_read==Some((state.epoch,state.published)) {
                        state.counts.export_in_overdue_read+=1;
                        eprintln!("读到本批数据末尾时已过接收日，无法从这次读取确定延迟原因。");
                    }
                    if !closing && record.contains(". SIHAI40 PING ") {
                        request_in_read=true;
                    } else if request_in_read && !closing {
                        if record.contains(". SIHAI69 WAIT ") { state.counts.wait_with_ping+=1; }
                        if record.contains(". SIHAI69 MISS ") { state.counts.miss_with_ping+=1; }
                    }
                    // The last scheduled ACK is not a process exit. Keep
                    // watching for later loads, invalid tails and shutdown.
                } else if partial.windows(5).any(|w| w==b"SIHAI") { return Err("invalid record"); }
                partial.clear();
            } else {
                if partial.len()>=1024*1024 { return Err("oversized line"); }
                partial.push(byte);
            }
        }
    }
    Err("schedule deadline expired; unconfirmed years remain")
}
