// Only the verified game may request a short, renewable lease. Never
// translate log strings into commands: only the four bounded integers
// from an engine-generated request may be returned.
use super::{runtime::Runtime, schedule::{Calendar,date},ticket,Ticket};

type Result<T> = std::result::Result<T,&'static str>;

#[derive(Clone, Copy, PartialEq)]
enum Phase { Sent, Echoed, Returned }

#[derive(Clone, Copy)]
struct Check {
    slot: (u32,u32),
    id: Ticket,
    phase: Phase,
}

#[derive(Default)]
pub(super) struct Lease {
    initial: Option<(u32,u32)>,
    issued: Option<(u32,u32,Ticket)>,
    pub(super) last_ack: Option<Ticket>,
    confirmed: Option<(u32,u32)>,
    check: Option<Check>,
    reset_pending: bool,
    reset_seen: bool,
    recovery_ack: bool,
}

impl Lease {
    pub(super) fn established(&self) -> bool { self.confirmed.is_some() }
    pub(super) fn start(&mut self, first: (u32,u32)) -> Result<()> {
        if self.initial.is_some() { return Err("second load requires a fresh session"); }
        self.initial = Some(first);
        Ok(())
    }
    pub(super) fn first_quarter(&self) -> Result<(u32,u32)> {
        let (year,month)=self.initial.ok_or("missing load date")?;
        Ok(match month {
            1..=2 => (year,2), 3..=5 => (year,5), 6..=8 => (year,8),
            9..=11 => (year,11), _ => (year+1,2),
        })
    }
    fn probe(&mut self, slot: (u32,u32), id: Ticket, calendar: &mut Calendar) -> Result<()> {
        let (year,month) = slot;
        let [a,b,c,d] = id;
        calendar.retire()?;
        calendar.send(format!("sihai40_{year}_{month}.txt"),
            format!("sh_runtime65_check = {{ A = {a} B = {b} C = {c} D = {d} }}\n"))?;
        self.check = Some(Check {slot,id,phase:Phase::Sent});
        self.issued = None;
        Ok(())
    }
    fn diagnostic(&mut self, prefix: &str, token: &str, calendar: &mut Calendar,
                  runtime: &mut Runtime, closing: bool) -> Result<()> {
        let (year,month,day) = date(prefix)?;
        let (action, fields) = token.split_once(' ').ok_or("missing diagnostic ticket")?;
        let check = self.check.as_mut().ok_or("unsolicited diagnostic receipt")?;
        if !calendar.probe_needed || check.slot!=(year,month) || check.id!=ticket(fields)? {
            return Err("wrong return-path check");
        }
        let quarterly = matches!(month,2|5|8|11);
        match action {
            "PROBE" if day==14 && check.phase==Phase::Sent
                && prefix.contains("] Log effect, common/scripted_effects/sihai_runtime.txt:")
                && prefix.ends_with(&format!("file: sihai40_{year}_{month}.txt line: 1")) => {
                if closing { return Err("return-path check interrupted by shutdown"); }
                calendar.retire()?;
                if quarterly {
                    if !runtime.ready()? { return Err("plugin unavailable during return-path check"); }
                    // The diagnostic path cannot deliver advice, even if the
                    // engine later revisits this date without a load callback.
                    let [a,b,c,d] = check.id;
                    calendar.send(format!("sihai39_{year}_{month}.txt"),
                        format!("log = \"SIHAI65 RETURN {a} {b} {c} {d}\"\n"))?;
                }
                check.phase = Phase::Echoed;
                calendar.counts.echoes += 1;
            }
            "RETURN" if quarterly && day==28 && check.phase==Phase::Echoed
                && prefix.ends_with(&format!("] Log effect, file: sihai39_{year}_{month}.txt line: 1")) => {
                if !closing { calendar.retire()?; }
                check.phase = Phase::Returned;
                calendar.counts.returns += 1;
                eprintln!("{year}.{month:02} 已收到通道检查回执，等待下月重新确认。");
            }
            _ => return Err("out-of-order or invalid diagnostic receipt"),
        }
        Ok(())
    }
    pub(super) fn line(&mut self, line: &str, calendar: &mut Calendar, first: u32, last: u32,
                       runtime: &mut Runtime, closing: bool) -> Result<()> {
        if let Some((prefix,token)) = line.split_once(". SIHAI65 ") {
            return self.diagnostic(prefix,token,calendar,runtime,closing);
        }
        if let Some(prefix) = line.strip_suffix(". SIHAI43 REANCHOR") {
            let (year,month,day) = date(prefix)?;
            // The game emits this immediately before ACK, only when the
            // dated request called for resetting stale strategic state.
            if day!=14 || !self.reset_pending || self.reset_seen
                || !self.issued.is_some_and(|(y,m,_)| (y,m)==(year,month))
                || !prefix.contains("] Log effect, common/scripted_effects/sihai_runtime.txt:")
                || !prefix.ends_with(&format!("file: sihai40_{year}_{month}.txt line: 1")) {
                return Err("unexpected activation reset");
            }
            self.reset_seen = true;
            return Ok(());
        }
        let Some((prefix,token)) = line.split_once(". SIHAI40 ") else { return Ok(()) };
        if !prefix.contains("] Log effect, common/scripted_effects/sihai_runtime.txt:") {
            return Err("unexpected activation source");
        }
        let (year,month,day) = date(prefix)?;
        if !(first..=last).contains(&year) || !(1..=12).contains(&month) {
            return Err("off-calendar lease");
        }
        if let Some(fields) = token.strip_prefix("PING ") {
            if closing { return Err("unprocessed activation request at exit"); }
            // One missed month can reuse the calendar. Longer gaps need a
            // new epoch, never a catch-up loop or a renewal of old intent.
            let now = year*12+month;
            if day!=2 { return Err("off-calendar challenge"); }
            let id = ticket(fields)?;
            if !runtime.ready()? { return Err("multithread runtime not verified"); }
            let anchor = self.initial.ok_or("challenge before campaign anchor")?;
            if self.confirmed.is_none() && self.check.is_none() && self.issued.is_none() && (year,month)<anchor {
                return Err("challenge predates campaign anchor");
            }
            if self.last_ack == Some(id) || self.issued.is_some_and(|(y,m,prior)| prior==id || (y,m)==(year,month))
                || self.check.is_some_and(|check| check.id==id || check.slot==(year,month)) {
                return Err("replayed outstanding challenge");
            }
            // A load clears the lease, not the evidence that this exact
            // dated ticket has already opened a request in this process.
            calendar.claim_request((year,month),id)?;
            let restored = calendar.probe_needed && self.check.is_some_and(|check|
                check.phase==Phase::Returned && check.slot.0*12+check.slot.1+1==now);
            if self.recovery_ack {
                // The proof entitled only the immediately following request
                // to seek activation. Its ACK never came. Prove the path again.
                calendar.check_gap(self)?;
                calendar.reload(true)?;
                calendar.probe_needed = true;
                self.recovery_ack = false;
            }
            if calendar.probe_needed && !restored {
                if self.check.is_some_and(|check| check.slot>(year,month)) {
                    calendar.reload(true)?;
                }
                return self.probe((year,month),id,calendar);
            }
            if restored {
                calendar.reload(false)?;
                // Keep the pause in Calendar until RESET and the new ACK
                // both arrive. RESUME may discard this Lease in between.
                *self = Self::default();
                self.start((year,month))?;
                self.reset_pending = true;
                self.recovery_ack = true;
            }
            // Some in-game loads omit the load on_action. Only a fresh,
            // dated engine challenge can establish a new timeline.
            let rewind = self.confirmed.is_some_and(|(y,m)| now <= y*12+m
                || self.issued.is_some_and(|(iy,im,_)| (year,month)<(iy,im)));
            // After START/RESUME even the first request or first receipt
            // can go missing. Never invent an anchor or accept a stale ACK.
            let late_start = !restored && self.confirmed.is_none() && (year,month)>anchor;
            let skipped = late_start || self.confirmed.is_some_and(|(y,m)| now > y*12+m+2);
            if rewind || skipped {
                if skipped {
                    calendar.check_gap(self)?;
                    eprintln!("检测到游戏月份跳过，取消尚未确认的建议。");
                } else {
                    calendar.discard_timeline(self)?;
                }
                calendar.reload(skipped)?;
                *self = Self::default();
                self.start((year,month))?;
                self.reset_pending = true;
                eprintln!("正在同步至 {year}.{month}.2，等待新的回执。");
            }
            if calendar.probe_needed && !self.recovery_ack { return self.probe((year,month),id,calendar); }
            let gap = match self.confirmed {
                None if self.initial == Some((year,month)) && self.issued.is_none() => false,
                Some((y,m)) if now == y*12+m+1 && self.issued.is_none() => false,
                Some((y,m)) if now == y*12+m+2 => true,
                _ => return Err("missing initial, repeated, reversed or excessive month gap"),
            };
            if gap {
                eprintln!("{year}.{month:02} 连接中断，已取消旧请求，等待游戏重新确认。");
            }
            let incomplete = calendar.advance((year,month),self)?;
            if calendar.probe_needed && !self.recovery_ack { return self.probe((year,month),id,calendar); }
            let partial = if incomplete || gap || skipped { "yes" } else { "no" };
            let [a,b,c,d] = id;
            // Export only inside the successful ACK branch, never on a
            // stale lease or a skipped first partial month after resume.
            let (annual, quarterly) = match month {
                11 => ("yes", "no"),
                2 | 5 | 8 => ("no", "yes"),
                _ => ("no", "no"),
            };
            let reset = if self.reset_pending { "yes" } else { "no" };
            let manual = if calendar.take_manual() { "yes" } else { "no" };
            calendar.send(format!("sihai40_{year}_{month}.txt"),
                format!("sh_runtime40_ack = {{ A = {a} B = {b} C = {c} D = {d} ANNUAL = {annual} QUARTERLY = {quarterly} PARTIAL = {partial} MANUAL = {manual} RESET = {reset} }}\n"))?;
            self.issued = Some((year,month,id));
            self.reset_seen = false;
            calendar.counts.issued += 1;
        } else if let Some(fields) = token.strip_prefix("ACK ") {
            if day!=14 || self.issued != Some((year,month,ticket(fields)?))
                || !prefix.ends_with(&format!("file: sihai40_{year}_{month}.txt line: 1")) {
                return Err("unknown activation receipt");
            }
            if self.recovery_ack!=calendar.probe_needed || self.reset_pending!=self.reset_seen
                || (self.recovery_ack && !self.reset_seen) {
                return Err("activation without confirmed timeline reset");
            }
            if !closing { calendar.retire()?; }
            if !closing && self.confirmed.is_none() { eprintln!("四海 AI 已连接（{year}.{month}.14 已确认规划程序和多线程插件）。"); }
            self.last_ack = self.issued.map(|(_,_,id)| id);
            self.issued = None;
            self.confirmed = Some((year,month));
            calendar.counts.confirmed(year,month,self.last_ack.ok_or("missing confirmed challenge")?);
            if self.recovery_ack {
                calendar.probe_needed = false;
                calendar.counts.reconnected += 1;
            }
            self.recovery_ack = false;
            self.reset_pending = false;
            self.reset_seen = false;
        } else { return Err("invalid activation record"); }
        Ok(())
    }
    pub(super) fn authorized(&self,year:u32,month:u32) -> bool {
        self.check.is_none() && self.confirmed == Some((year,month)) && self.issued.is_none()
    }
    pub(super) fn awaiting(&self,year:u32,month:u32,id:Ticket) -> bool {
        self.check.is_none() && self.issued == Some((year,month,id))
    }
    pub(super) fn finish(&self) -> Result<()> {
        if self.initial.is_none() { return Err("no campaign anchor before exit"); }
        if self.issued.is_some() { return Err("last activation unconfirmed"); }
        if self.confirmed.is_none() { return Err("no activation receipt on current timeline"); }
        Ok(())
    }
}
