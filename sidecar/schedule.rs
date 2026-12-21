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

struct Calendar {
    root: PathBuf,
    first: u32,
    last: u32,
    current: Option<(u32,u32)>,
    published: Option<(u32,u32)>,
    data: String,
    pending: super::Proposals,
    vetoed: usize,
    accepted: usize,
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

impl Calendar {
    fn finish(&self) -> Result<()> {
        if let Some((year,month)) = self.published {
            eprintln!("{year}.{month:02}: accepted={} vetoed={} unresolved={} imported={}",
                self.accepted,self.vetoed,self.pending.len(),self.imported);
            if !self.imported || !self.pending.is_empty() {
                return Err("unconfirmed return; no retry");
            }
        }
        Ok(())
    }

    fn line(&mut self, line: &str, lease: &super::heartbeat::Lease, runtime: &mut super::runtime::Runtime) -> Result<()> {
        if line.ends_with(". SIHAI39_IMPORTED") && line.contains("] Log effect,") {
            let (year,month,day) = date(line)?;
            if self.published != Some((year,month)) || day != 28 || self.imported {
                return Err("unexpected import receipt");
            }
            self.imported = true;
            if !self.pending.is_empty() { self.finish()?; }
            return Ok(());
        }
        let Some((prefix,token)) = line.split_once(". SIHAI39 ") else { return Ok(()) };
        if !prefix.contains("] Log effect, common/scripted_effects/sihai_bridge.txt:") {
            return Ok(());
        }
        let (year,month,day) = date(prefix)?;
        if token.starts_with("ADVICE ") || token.starts_with("VETO ") {
            if self.published != Some((year,month)) || day != 28 || self.imported {
                return Err("unexpected advice receipt");
            }
            let mut parts = token.splitn(3,' ');
            let verdict = parts.next().ok_or("missing verdict")?;
            let axis = parts.next().ok_or("missing axis")?;
            let id = super::ticket(parts.next().ok_or("missing receipt ticket")?)?;
            if self.pending.remove(&id) != Some(axis) {
                return Err("duplicate, unknown or mismatched receipt");
            }
            if verdict == "VETO" { self.vetoed += 1; } else { self.accepted += 1; }
            return Ok(());
        }
        if day != 16 || !matches!(month,2|5|8|11) || !(self.first..=self.last).contains(&year) {
            return Err("off-calendar batch");
        }
        if token == "BEGIN" {
            let next = match self.published {
                None => lease.first_quarter()?,
                Some((y,11)) => (y+1,2),
                Some((y,m)) => (y,m+3),
            };
            if !lease.authorized(year,month) || self.current.is_some() || next != (year,month) {
                return Err("nested, repeated or skipped frame");
            }
            self.finish()?;
            self.current = Some((year,month));
            self.data.clear();
        }
        if self.current != Some((year,month)) { return Err("missing begin"); }
        self.data.push_str(line);
        self.data.push('\n');
        if self.data.len() > 8*1024*1024 { return Err("oversized frame"); }
        if token == "END" {
            let (orders,plans) = super::compile(&self.data, month == 11)?;
            let count = plans.len();
            if !runtime.ready()? { return Err("plugin disappeared before quarterly delivery"); }
            publish(&self.root,&format!("sihai39_{year}_{month}.txt"),&orders)?;
            self.current = None;
            self.published = Some((year,month));
            self.pending = plans;
            self.vetoed = 0;
            self.accepted = 0;
            self.imported = false;
            eprintln!("{year}.{month:02}: published {count} proposals, awaiting engine receipts");
        }
        Ok(())
    }
}

pub(super) fn start(mut args: impl Iterator<Item=OsString>, resume:bool) -> Result<()> {
    let source = PathBuf::from(args.next().ok_or("source required")?);
    let root = PathBuf::from(args.next().ok_or("new absolute profile path required")?);
    let entry = PathBuf::from(args.next().ok_or("protected entry required")?);
    let first = number(args.next(),1,99000)?;
    let years = number(args.next(),1,500)?;
    let last = first + years - 1;
    let seconds = number(args.next(),1,86400)?;
    if args.next().is_some() || !root.is_absolute() || root.file_name().is_none() {
        return Err("use --play SOURCE NEW_PROFILE PROTECTED_ENTRY FIRST_YEAR YEARS TIMEOUT_SECONDS");
    }
    #[cfg(windows)]
    super::profile::preflight(&source,&root)?;
    fs::create_dir(&root).map_err(|_| "profile must be new")?;
    #[cfg(not(windows))]
    let root = root.canonicalize().map_err(|_| "profile path")?;
    super::profile::prepare(&source,&root)?;
    if resume {
        if root.parent()!=Some(source.as_path()) { return Err("expected profile directly under package"); }
        super::profile::stage_save(&source.join("import/continue.sav"),&root)?;
        eprintln!("Use Load Game and choose the isolated non-Ironman single-player copy.");
    }
    let mut commands = String::new();
    for year in first..=last {
        for month in 1..=12 {
            commands.push_str(&format!("{year}.{month:02}.02 = \"effect sh_runtime40_ping = yes\"\n"));
            commands.push_str(&format!("{year}.{month:02}.14 = \"effect_file sihai40_{year}_{month}.txt\"\n"));
            if matches!(month,2|5|8|11) {
                let effect = if month==11 { "sh_bridge39_export" } else { "sh_posture42_export" };
                commands.push_str(&format!("{year}.{month:02}.16 = \"effect {effect} = yes\"\n"));
                commands.push_str(&format!("{year}.{month:02}.28 = \"effect_file sihai39_{year}_{month}.txt\"\n"));
            }
        }
    }
    publish(&root,"commands_at_date.txt",&commands)?;
    let mut runtime = super::runtime::Runtime::launch(&entry,&root)?;
    let result = watch(root,first,last,seconds,resume,&mut runtime);
    if let Err(reason) = result {
        eprintln!("Sihai planning stopped: {reason}. Exit the game via its menu. No restart.");
    }
    let exit = runtime.wait();
    if let Err(reason) = exit { eprintln!("MT shutdown: {reason}"); }
    result.and(exit)
}

fn watch(root: PathBuf,first:u32,last:u32,seconds:u32,resume:bool,runtime:&mut super::runtime::Runtime) -> Result<()> {
    let mut lease = super::heartbeat::Lease::default();
    if !resume { lease.start((first,1))?; }
    let mut state = Calendar {root,first,last,current:None,published:None,data:String::new(),
        pending:super::Proposals::new(),vetoed:0,accepted:0,imported:false};
    let path = state.root.join("logs/game.log");
    let deadline = Instant::now()+Duration::from_secs(u64::from(seconds));
    let mut input: Option<File> = None;
    let mut offset = 0u64;
    let mut buf = [0u8;65536];
    let mut partial = Vec::new();
    let mut checked = false;
    let mut poll = Instant::now();
    while Instant::now() < deadline {
        if Instant::now() >= poll {
            if runtime.exited()? {
                if state.current.is_some() { return Err("unfinished quarterly export"); }
                state.finish()?;
                return lease.finish();
            }
            if !checked { checked = runtime.ready()?; }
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
        if file.metadata().map_err(|_| "session log status")?.len() < offset {
            return Err("log truncated");
        }
        let n = file.read(&mut buf).map_err(|_| "read failed")?;
        if n==0 { thread::sleep(Duration::from_millis(100)); continue; }
        offset += n as u64;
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
                    if message.ends_with(". SIHAI43 RESUME") && message.contains("sihai_start.txt line:") {
                        let (y,m,d)=date(message)?;
                        if !resume || !(first..=last).contains(&y) || !(1..=12).contains(&m)
                            || !(1..=30).contains(&d) { return Err("unexpected load or invalid date"); }
                        let next = if d<2 { (y,m) } else if m==12 { (y+1,1) } else { (y,m+1) };
                        if next.0>last { return Err("no complete activation window remains"); }
                        lease.start(next)?;
                        // Scheduled imports from before the load have no matching export.
                        // Pre-fill only those orphan reads with harmless log entries.
                        if d>=2 && d<14 {
                            publish(&state.root,&format!("sihai40_{y}_{m}.txt"),"log = SIHAI43_SKIP_OLD_PING\n")?;
                        }
                        if d>=2 && d<28 && matches!(m,2|5|8|11) {
                            publish(&state.root,&format!("sihai39_{y}_{m}.txt"),"log = SIHAI43_SKIP_OLD_BATCH\n")?;
                        }
                        eprintln!("Loaded at {y}.{m}.{d}; first fresh cycle {}.{}",next.0,next.1);
                    }
                    if resume && message.contains("sihai_start.txt line:") && message.contains(". SIHAI START ") {
                        return Err("expected a loaded campaign, not a new game");
                    }
                    let complete = state.published.filter(|_| state.imported && state.pending.is_empty());
                    lease.line(record,&state.root,first,last,runtime,complete)?;
                    state.line(record,&lease,runtime)?;
                    if lease.completed(last) {
                        state.finish()?;
                        return lease.finish();
                    }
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
