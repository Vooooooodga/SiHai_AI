// Only the verified game may request a short, renewable lease. Never
// translate log strings into commands: only the four bounded integers
// from an engine-generated request may be returned.
use std::path::Path;
use super::{runtime::Runtime, schedule::{date,publish},ticket,Ticket};

type Result<T> = std::result::Result<T,&'static str>;
#[derive(Default)]
pub(super) struct Lease {
    initial: Option<(u32,u32)>,
    issued: Option<(u32,u32,Ticket)>,
    confirmed: Option<(u32,u32)>,
}

impl Lease {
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
    pub(super) fn line(&mut self, line: &str, root: &Path, first: u32, last: u32,
                       runtime: &mut Runtime, complete: Option<(u32,u32)>) -> Result<()> {
        let Some((prefix,token)) = line.split_once(". SIHAI40 ") else { return Ok(()) };
        if !prefix.contains("] Log effect, common/scripted_effects/sihai_runtime.txt:") {
            return Ok(());
        }
        let (year,month,day) = date(prefix)?;
        if !(first..=last).contains(&year) || !(1..=12).contains(&month) {
            return Err("off-calendar lease");
        }
        if let Some(fields) = token.strip_prefix("PING ") {
            let expected = match self.confirmed {
                None => self.initial.ok_or("expected single-player resume event before activation")?,
                Some((y,12)) => (y+1,1),
                Some((y,m)) => (y,m+1),
            };
            if day!=2 || self.issued.is_some() || expected != (year,month) {
                return Err("unconfirmed, missing or repeated game month");
            }
            // Never renew a session which stopped importing the quarterly plans.
            if self.confirmed.is_some() && month % 3 == 0 && complete != Some((year,month-1)) {
                return Err("quarterly batch incomplete before renewal");
            }
            let id = ticket(fields)?;
            if !runtime.ready()? { return Err("multithread runtime not verified"); }
            let [a,b,c,d] = id;
            // Export only inside the successful ACK branch, never on a
            // stale lease or a skipped first partial month after resume.
            let (annual, quarterly) = match month {
                11 => ("yes", "no"),
                2 | 5 | 8 => ("no", "yes"),
                _ => ("no", "no"),
            };
            publish(root,&format!("sihai40_{year}_{month}.txt"),
                &format!("sh_runtime40_ack = {{ A = {a} B = {b} C = {c} D = {d} ANNUAL = {annual} QUARTERLY = {quarterly} }}\n"))?;
            self.issued = Some((year,month,id));
        } else if let Some(fields) = token.strip_prefix("ACK ") {
            if day!=14 || self.issued != Some((year,month,ticket(fields)?)) {
                return Err("unknown activation receipt");
            }
            if self.confirmed.is_none() { eprintln!("Rust + MT handshake confirmed on {year}.{month}.14"); }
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
