// Only the verified game may request a short, renewable lease. Never
// translate log strings into commands: only the four bounded integers
// from an engine-generated request may be returned.
use super::{runtime::Runtime, schedule::{Calendar,date},ticket,Ticket};

type Result<T> = std::result::Result<T,&'static str>;
#[derive(Default)]
pub(super) struct Lease {
    initial: Option<(u32,u32)>,
    issued: Option<(u32,u32,Ticket)>,
    pub(super) last_ack: Option<Ticket>,
    confirmed: Option<(u32,u32)>,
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
    pub(super) fn line(&mut self, line: &str, calendar: &mut Calendar, first: u32, last: u32,
                       runtime: &mut Runtime, closing: bool) -> Result<()> {
        let Some((prefix,token)) = line.split_once(". SIHAI40 ") else { return Ok(()) };
        if !prefix.contains("] Log effect, common/scripted_effects/sihai_runtime.txt:") {
            return Ok(());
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
            // Some in-game loads omit the load on_action. Only a fresh,
            // dated engine challenge can establish a new timeline.
            let rewind = self.confirmed.is_some_and(|(y,m)| now <= y*12+m);
            let skipped = self.confirmed.is_some_and(|(y,m)| now > y*12+m+2);
            if self.last_ack == Some(id) || self.issued.is_some_and(|(_,_,prior)| prior==id) {
                return Err("replayed outstanding challenge");
            }
            if rewind || skipped {
                if skipped {
                    calendar.check_gap()?;
                    eprintln!("Forward gap after {:?}; invalidating outstanding work", self.confirmed);
                }
                calendar.reload(skipped)?;
                *self = Self::default();
                self.start((year,month))?;
                eprintln!("Re-anchoring at {year}.{month}.2; waiting for a fresh receipt");
            }
            let gap = match self.confirmed {
                None if self.initial == Some((year,month)) && self.issued.is_none() => false,
                Some((y,m)) if now == y*12+m+1 && self.issued.is_none() => false,
                Some((y,m)) if now == y*12+m+2 => true,
                _ => return Err("missing initial, repeated, reversed or excessive month gap"),
            };
            if gap {
                eprintln!("{year}.{month:02}: activation gap; abandoning old request, awaiting fresh ACK");
            }
            let incomplete = calendar.advance((year,month),self.first_quarter()?)?;
            let partial = if incomplete || gap || skipped { "yes" } else { "no" };
            let [a,b,c,d] = id;
            // Export only inside the successful ACK branch, never on a
            // stale lease or a skipped first partial month after resume.
            let (annual, quarterly) = match month {
                11 => ("yes", "no"),
                2 | 5 | 8 => ("no", "yes"),
                _ => ("no", "no"),
            };
            let reset = if rewind || skipped { "yes" } else { "no" };
            let manual = if calendar.take_manual() { "yes" } else { "no" };
            calendar.send(format!("sihai40_{year}_{month}.txt"),
                format!("sh_runtime40_ack = {{ A = {a} B = {b} C = {c} D = {d} ANNUAL = {annual} QUARTERLY = {quarterly} PARTIAL = {partial} MANUAL = {manual} RESET = {reset} }}\n"))?;
            self.issued = Some((year,month,id));
        } else if let Some(fields) = token.strip_prefix("ACK ") {
            if day!=14 || self.issued != Some((year,month,ticket(fields)?)) {
                return Err("unknown activation receipt");
            }
            if self.confirmed.is_none() { eprintln!("Rust + MT handshake confirmed on {year}.{month}.14"); }
            if !closing { calendar.retire()?; }
            self.last_ack = self.issued.map(|(_,_,id)| id);
            self.issued = None;
            self.confirmed = Some((year,month));
        } else { return Err("invalid activation record"); }
        Ok(())
    }
    pub(super) fn authorized(&self,year:u32,month:u32) -> bool {
        self.confirmed == Some((year,month)) && self.issued.is_none()
    }
    pub(super) fn completed(&self, last: u32) -> bool {
        self.confirmed == Some((last,12)) && self.issued.is_none()
    }
    pub(super) fn finish(&self) -> Result<()> {
        if self.issued.is_some() { return Err("last activation unconfirmed"); }
        if self.confirmed.is_none() { return Err("no game activation receipt"); }
        Ok(())
    }
}
