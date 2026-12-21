// Only the existing protected entry may start the game. In particular,
// six.pending belongs exclusively to that entry. Never remove or create it.
use std::path::Path;
type Check<T> = Result<T, &'static str>;

#[cfg(not(any(all(target_os = "macos", target_arch = "aarch64"),all(windows,target_arch="x86_64"))))]
pub(super) struct Runtime;
#[cfg(not(any(all(target_os = "macos", target_arch = "aarch64"),all(windows,target_arch="x86_64"))))]
impl Runtime {
    pub(super) fn launch(_: &Path, _: &Path) -> Check<Self> {
        Err("requires Windows x64 or native Apple Silicon macOS")
    }
    pub(super) fn exited(&mut self) -> Check<bool> { Err("unsupported runtime") }
    pub(super) fn ready(&mut self) -> Check<bool> { Err("unsupported runtime") }
    pub(super) fn wait(self) -> Check<&'static str> { Err("unsupported runtime") }
}

#[cfg(all(target_os = "macos", target_arch = "aarch64"))]
pub(super) use apple::Runtime;

#[cfg(all(target_os = "macos", target_arch = "aarch64"))]
mod apple {
    use super::{Check, Path};
    use std::{
        collections::BTreeSet,
        env, fs,
        io::{BufRead, BufReader, ErrorKind, Read},
        os::unix::fs::MetadataExt,
        path::PathBuf,
        process::{Child, Command, Stdio},
    };

    const GAME: &str = "7187791D-5227-3B7C-A4D1-E39760ED1DA2";
    const LIB: &str = "B58F8EF7-FE57-3451-8B8A-67DFC2497BB7";
    const FALLBACK: &str = "fallback=pending-or-guard-unavailable";

    #[derive(PartialEq, Eq, Clone, Copy)]
    struct Id(u64, u64);
    fn id(m: &fs::Metadata) -> Id { Id(m.dev(),m.ino()) }

    fn ordinary(path: &Path, directory: bool) -> Check<fs::Metadata> {
        let m = path.symlink_metadata().map_err(|_| "required runtime path missing")?;
        if !path.is_absolute() || path.canonicalize().ok().as_deref() != Some(path)
            || if directory { !m.is_dir() } else { !m.is_file() || m.nlink()!=1 }
        { return Err("runtime paths must be absolute, ordinary and unaliased"); }
        Ok(m)
    }

    fn uuid(path: &Path, value: &str) -> Check<()> {
        ordinary(path,false)?;
        let output = Command::new("/usr/bin/dwarfdump").arg("--uuid").arg(path)
            .output().map_err(|_| "cannot inspect installed Mach-O UUID")?;
        let expected = format!("UUID: {value} (arm64) ");
        if !output.status.success() || !String::from_utf8_lossy(&output.stdout)
            .lines().any(|line| line.starts_with(&expected)) {
            return Err("unsupported Stellaris or multithreading build");
        }
        Ok(())
    }

    // The caller must explicitly supply the same protected entry already
    // selected for ordinary Steam single-player launches. Do not search for
    // scripts or choose the first matching directory. This trusts the local
    // user's installed launcher configuration, not a path in a downloaded mod.
    fn trusted(entry: &Path, base: &Path, game: &Path) -> Check<Id> {
        let home=PathBuf::from(env::var_os("HOME").ok_or("no account home")?);
        let user=ordinary(&home,true)?.uid();
        let account=Command::new("/usr/bin/id").arg("-u").output()
            .map_err(|_| "cannot identify local account")?;
        if home.parent()!=Some(Path::new("/Users")) || !account.status.success()
            || account.stdout!=format!("{user}\n").as_bytes() {
            return Err("only the current account's local Steam library is supported");
        }
        let installed=home.join("Library/Application Support/Steam/steamapps/common/Stellaris");
        let name=base.file_name().and_then(|s|s.to_str()).ok_or("missing entry name")?;
        let suffix=name.strip_prefix("Stellaris-M2Pro.").ok_or("unsupported protection profile")?;
        if game!=installed || suffix.len()!=8 || !suffix.bytes().all(|b| b.is_ascii_alphanumeric())
            || entry!=base.join("launch") {
            return Err("use the protected default entry in the local Steam library");
        }
        let cfg=game.join("launcher-settings.json");
        let folder=ordinary(base,true)?;
        let script=ordinary(entry,false)?;
        let config=ordinary(&cfg,false)?;
        if user==0 || folder.uid()!=user || script.uid()!=user || config.uid()!=user
            || folder.mode() & 0o077 != 0 || script.mode() & 0o7777 != 0o700
            || config.mode() & 0o022 != 0 || config.len()>1024*1024 {
            return Err("protected launcher ownership or permissions mismatch");
        }
        let expected=format!("./{name}/launch");
        for (key,want) in [("gameId","stellaris"),("distPlatform","steam"),
            ("rawVersion","v4.6.2"),("exePath",expected.as_str())] {
            let out=Command::new("/usr/bin/plutil").args(["-extract",key,"raw","-o","-"])
                .arg(&cfg).output().map_err(|_| "cannot inspect installed launcher settings")?;
            if !out.status.success() || out.stdout.strip_suffix(b"\n").unwrap_or(&out.stdout)!=want.as_bytes() {
                return Err("entry does not match the installed Steam single-player configuration");
            }
        }
        Ok(id(&script))
    }

    fn runs(dir: &Path) -> Check<BTreeSet<PathBuf>> {
        let mut paths = BTreeSet::new();
        for item in fs::read_dir(dir).map_err(|_| "cannot inventory protected logs")? {
            let e = item.map_err(|_| "incomplete protected log inventory")?;
            if e.file_name().to_string_lossy().starts_with("steam.") { paths.insert(e.path()); }
        }
        Ok(paths)
    }

    struct Live {
        dir: PathBuf,
        files: [Id; 3],
        pid: u32,
        six: bool,
        header: String,
        prefix: Vec<u8>,
    }
    pub(crate) struct Runtime {
        entry: Child,
        logs: PathBuf,
        exe: PathBuf,
        previous: BTreeSet<PathBuf>,
        guarded: bool,
        live: Option<Live>,
    }

    // The entry writes a date, its own PID, an optional fallback line, and
    // finally the child PID. A successful duplicate request has no such run.
    fn status(path: &Path) -> Check<String> {
        if ordinary(path,false)?.len()>4096 { return Err("oversized entry status"); }
        fs::read_to_string(path).map_err(|_| "cannot read entry status")
    }

    fn profile(header: &str, parent: u32, guarded: bool) -> Check<Option<(u32,bool)>> {
        if header.contains("mode=vanilla") { return Err("entry fell back to vanilla"); }
        if !header.ends_with('\n') { return Ok(None); }
        let mut lines=header.lines();
        let _date=lines.next();
        let Some(entry)=lines.next() else { return Ok(None) };
        if entry!=format!("entry_pid={parent} arch=arm64") { return Err("unexpected protected entry PID"); }
        let mut mode=lines.next();
        let six=mode!=Some(FALLBACK);
        if !six { mode=lines.next(); }
        let Some(mode)=mode else { return Ok(None) };
        if guarded && six { return Err("pending protection no longer matches"); }
        let pid=mode.split_whitespace().nth(1).and_then(|s| s.strip_prefix("pid="))
            .and_then(|n| n.parse::<u32>().ok()).filter(|&n| n>1 && n!=parent)
            .ok_or("invalid game PID")?;
        let flag=u8::from(six);
        let kind=if six {"six"} else {"distance-only"};
        if lines.next().is_some() || mode!=format!("mode={kind} pid={pid} matrix=6 ai={flag} scheduler={flag} threads_from_parent=0") {
            return Err("unexpected profile or game already exited");
        }
        Ok(Some((pid,six)))
    }

    fn child_matches(pid: u32, parent: u32, exe: &Path) -> Check<()> {
        let output=Command::new("/bin/ps").args(["-ww","-p",&pid.to_string(),"-o","ppid=,comm="])
            .output().map_err(|_| "cannot verify live game")?;
        let row=std::str::from_utf8(&output.stdout).map_err(|_| "invalid process path")?.trim();
        let (ppid,command)=row.split_once(char::is_whitespace).ok_or("game process absent")?;
        if !output.status.success() || ppid!=parent.to_string() || Path::new(command.trim_start())!=exe {
            return Err("game path or parent differs from protected entry");
        }
        Ok(())
    }

    // Parse complete lines only. Do not depend on a particular load address,
    // TID, topology, or on whether a new galaxy has needed a matrix solve.
    fn plugin_prefix(path: &Path, exe: &Path, six: bool) -> Check<Option<Vec<u8>>> {
        let mut buf=Vec::new();
        fs::File::open(path).map_err(|_| "plugin log open")?.take(256*1024)
            .read_to_end(&mut buf).map_err(|_| "plugin log read")?;
        let counts: [usize; 6]=if six {[5,1,8,22,12,9]} else {[0,1,0,0,0,0]};
        let names=["scheduler","distmatrix","ai","popmod","daily_micro","render"];
        let mut modules=0usize;
        let mut hooks=0usize;
        let mut matrix=false;
        let mut used=0;
        let mut ready=None;
        for bytes in buf.split_inclusive(|b| *b==b'\n') {
            if bytes.last()!=Some(&b'\n') { break; }
            let line=std::str::from_utf8(bytes).map_err(|_| "bad plugin record")?.trim_end();
            let msg=line.strip_prefix("[stellaris_mt ").and_then(|s|s.split_once("] "))
                .ok_or("unexpected plugin log format")?.1;
            if used==0 {
                if !msg.starts_with("INIT   Stellaris v4.6.2 (9281) arm64 verified: base=0x")
                    || !msg.ends_with(&format!(" uuid={GAME} exe=\"{}\"",exe.display())) {
                    return Err("game INIT identity mismatch");
                }
            } else if msg.starts_with("INIT ") || msg.starts_with("SHUTDOWN ") {
                return Err("unexpected plugin restart or shutdown");
            } else if msg.starts_with("HOOK ") {
                if !msg.starts_with("HOOK   OK ") || ready.is_some() { return Err("unexpected detour"); }
                hooks+=1;
                matrix |= msg.split_whitespace().nth(2)==Some("RecalcGalacticDistanceMatrix");
            } else if msg.starts_with("MODULE ") {
                if modules>=6 || ready.is_some() { return Err("unexpected module"); }
                let name=names[modules];
                let count=counts[modules];
                let enabled=u8::from(count!=0);
                let expected=format!("MODULE opt_mac_{name} enabled={enabled} installed={enabled} hooks_ok={count} hooks_failed=0");
                if msg.split_whitespace().take(6).collect::<Vec<_>>().join(" ")!=expected
                    || hooks!=counts[..=modules].iter().sum::<usize>()
                    || (name=="distmatrix" && (!matrix || !msg.contains("p_threads=6,")))
                    || (six && name=="scheduler" && (!msg.contains("amp=1(")
                        || !msg.contains("slab=0 wakefix=0 isb_spin=0 timer=0 pop=0 midtick_hz=15")))
                    || (six && name=="popmod" && !msg.contains("lazy_tree=ON"))
                    || (six && name=="render" && (!msg.contains("gui=1(tree=0)") || !msg.contains("vbo_orphan=0"))) {
                    return Err("module ordering, detours or thread configuration mismatch");
                }
                modules+=1;
            } else if msg.starts_with("READY ") {
                let n=if six {6} else {1};
                if modules!=6 || ready.is_some() || !msg.starts_with(&format!("READY  modules_installed={n}/6 detours={hooks} patches=0 ")) {
                    return Err("incomplete plugin READY");
                }
                ready=Some(used+bytes.len());
            }
            used+=bytes.len();
        }
        if let Some(n)=ready { buf.truncate(n); return Ok(Some(buf)); }
        if buf.len()>=256*1024 { return Err("missing READY in startup window"); }
        Ok(None)
    }

    impl Live {
        fn identities(&self) -> Check<()> {
            let files=[id(&ordinary(&self.dir,true)?),id(&ordinary(&self.dir.join("status.txt"),false)?),
                id(&ordinary(&self.dir.join("plugin.log"),false)?)];
            if files!=self.files { return Err("run directory or logs replaced"); }
            Ok(())
        }

        fn finish(&self) -> Check<()> {
            self.identities()?;
            let end=status(&self.dir.join("status.txt"))?;
            let mut trailer=end.strip_prefix(&self.header).ok_or("status overwritten")?.lines();
            let verified=if self.six {"verified=arm64-six-distance6-hooks57-clean-exit"}
                else {"verified=arm64-distance6-hook1-clean-exit"};
            if trailer.next().unwrap_or("").is_empty() || trailer.next()!=Some("exit=0")
                || trailer.next()!=Some(verified) || trailer.next().is_some() {
                return Err("protected launcher did not confirm clean shutdown");
            }
            let mut input=BufReader::new(fs::File::open(self.dir.join("plugin.log")).map_err(|_| "missing final plugin log")?);
            let mut prefix=vec![0;self.prefix.len()];
            input.read_exact(&mut prefix).map_err(|_| "plugin startup evidence truncated")?;
            if prefix!=self.prefix { return Err("plugin startup evidence changed"); }
            let mut done=false;
            for line in input.lines() {
                let line=line.map_err(|_| "plugin shutdown read")?;
                let msg=line.split_once("] ").ok_or("malformed plugin record")?.1;
                if done || ["INIT ","MODULE ","HOOK ","READY "].iter().any(|&tag| msg.starts_with(tag)) {
                    return Err("unexpected record after plugin initialization");
                }
                // A PopMod shutdown announcement alone is not completion.
                done=msg=="SHUTDOWN complete.";
            }
            if !done { return Err("missing final plugin shutdown"); }
            Ok(())
        }
    }

    impl Runtime {
        pub(crate) fn launch(entry: &Path, isolated: &Path) -> Check<Self> {
            let base=entry.parent().ok_or("missing protected runtime path")?;
            let game=base.parent().ok_or("missing game directory")?;
            let approved=trusted(entry,base,game)?;
            let logs=base.join("Logs");
            let exe=game.join("stellaris.app/Contents/MacOS/stellaris");
            let lib=base.join("Engine/libstellaris_mt.dylib");
            ordinary(&logs,true)?;
            ordinary(&base.join("launch.lock"),false)?;
            ordinary(isolated,true)?;
            if isolated.starts_with(game) || isolated.to_str().is_none()
                || isolated.join("logs").symlink_metadata().err().map(|e|e.kind())!=Some(ErrorKind::NotFound) {
                return Err("expected a fresh isolated game directory");
            }
            ordinary(&isolated.join("mod/sihai"),true)?;
            for name in ["mod/sihai.mod","mod/sihai/descriptor.mod","dlc_load.json","commands_at_date.txt"] {
                ordinary(&isolated.join(name),false)?;
            }
            let guarded=match base.join("six.pending").symlink_metadata() {
                Ok(m) if m.is_dir()=>true,
                Err(e) if e.kind()==ErrorKind::NotFound=>false,
                _=>return Err("invalid pending protection"),
            };
            // Reject inherited injection chains rather than altering them.
            if env::vars_os().any(|(k,v)| !v.is_empty() && (k.to_string_lossy().starts_with("DYLD_")
                || k=="STEAM_DYLD_INSERT_LIBRARIES" || k=="M2PRO_STEAM_REEXEC")) {
                return Err("launch from a clean native environment");
            }
            uuid(&exe,GAME)?;
            uuid(&lib,LIB)?;
            let existing=Command::new("/usr/bin/pgrep").args(["-x","stellaris"])
                .stdout(Stdio::null()).status().map_err(|_| "cannot check active games")?;
            if existing.code()!=Some(1) { return Err("active game or process check unavailable"); }
            crate::profile::stage_difficulty(game,isolated)?;
            let previous=runs(&logs)?;
            // The entry keeps the authoritative flock. Do not copy its
            // injection logic, override flags, or retry a declined launch.
            if id(&ordinary(entry,false)?)!=approved { return Err("protected entry replaced"); }
            let entry=Command::new(entry).current_dir(game)
                .arg(format!("-userdir={}",isolated.display())).arg("-windowed")
                .stdin(Stdio::null()).env("PATH","/usr/bin:/bin:/usr/sbin:/sbin")
                .spawn().map_err(|_| "cannot launch protected runtime")?;
            Ok(Self{entry,logs,exe,previous,guarded,live:None})
        }

        pub(crate) fn exited(&mut self) -> Check<bool> {
            self.entry.try_wait().map(|s| s.is_some()).map_err(|_| "entry status unavailable")
        }

        pub(crate) fn ready(&mut self) -> Check<bool> {
            if self.exited()? { return Err("entry already exited"); }
            if self.live.is_none() {
                let current=runs(&self.logs)?;
                let mut fresh=current.difference(&self.previous);
                let Some(dir)=fresh.next() else { return Ok(false) };
                if fresh.next().is_some() { return Err("ambiguous new protected runs"); }
                let run_id=id(&ordinary(dir,true)?);
                let state=dir.join("status.txt");
                let plugin=dir.join("plugin.log");
                if !state.try_exists().map_err(|_| "status metadata unavailable")? { return Ok(false); }
                let state_id=id(&ordinary(&state,false)?);
                let header=status(&state)?;
                let Some((pid,six))=profile(&header,self.entry.id(),self.guarded)? else { return Ok(false) };
                if !plugin.try_exists().map_err(|_| "plugin metadata unavailable")? { return Ok(false); }
                let plugin_id=id(&ordinary(&plugin,false)?);
                let Some(prefix)=plugin_prefix(&plugin,&self.exe,six)? else { return Ok(false) };
                self.live=Some(Live{dir:dir.clone(),files:[run_id,state_id,plugin_id],pid,six,header,prefix});
            }
            let live=self.live.as_ref().ok_or("missing runtime binding")?;
            live.identities()?;
            if status(&live.dir.join("status.txt"))?!=live.header
                || plugin_prefix(&live.dir.join("plugin.log"),&self.exe,live.six)?.as_ref()!=Some(&live.prefix) {
                return Err("protected runtime ended or evidence changed");
            }
            child_matches(live.pid,self.entry.id(),&self.exe)?;
            if self.exited()? { return Err("entry ended during verification"); }
            Ok(true)
        }

        pub(crate) fn wait(mut self) -> Check<&'static str> {
            // No kill, detach, restart, fallback or edits to protected files.
            let rc=self.entry.wait().map_err(|_| "protected entry not reaped")?;
            if !rc.success() { return Err("protected entry or game failed"); }
            let live = self.live.ok_or("game identity never verified; possible duplicate or fallback")?;
            live.finish()?;
            Ok(if live.six { "arm64-six" } else { "arm64-distance-only" })
        }
    }
}

#[cfg(all(windows,target_arch="x86_64"))]
pub(super) use win64::Runtime;

#[cfg(all(windows,target_arch="x86_64"))]
mod win64 {
    use super::{Check, Path};
    use crate::profile::{ordinary_dir, ordinary_file};
    use std::{env, fs, io::{ErrorKind, Read}, path::PathBuf,
              process::{Child,Command,Stdio}, time::SystemTime};

    pub(crate) struct Runtime {
        game: Child,
        log: PathBuf,
        started: SystemTime,
        confirmed: bool,
    }

    fn processes() -> Check<bool> {
        let system = PathBuf::from(env::var_os("SystemRoot").ok_or("missing Windows root")?);
        let list = system.join("System32/tasklist.exe");
        ordinary_file(&list)?;
        let out = Command::new(list).args(["/FI","IMAGENAME eq stellaris.exe","/FO","CSV","/NH"])
            .output().map_err(|_| "cannot query active games")?;
        if !out.status.success() || out.stdout.is_empty() || !out.stderr.is_empty() {
            return Err("active game check unavailable");
        }
        Ok(String::from_utf8_lossy(&out.stdout).to_ascii_lowercase().contains("\"stellaris.exe\""))
    }

    // The official Win64 plugin recreates its own log. Never accept yesterday's
    // module summary, a different child, a 3.14 target or a partial installation.
    fn evidence(text: &str, pid: u32) -> Check<bool> {
        let header = format!("stellaris_mt v1.2.0 initialized (pid={pid},");
        let mut init = false;
        let mut distance = false;
        for line in text.split_terminator('\n') {
            if line.contains("stellaris_mt shutdown complete") || line.contains("safe pass-through") {
                return Err("MT inactive or unloaded");
            }
            if line.contains(" initialized (pid=") && line.contains("stellaris_mt ") {
                if init || !line.contains(&header) ||
                    !line.contains("is_stellaris=1, target=Corona Borealis v4.6.2 (9281),") {
                    return Err("wrong MT build, game target or process");
                }
                init=true;
            }
            if let Some((_,summary)) = line.split_once("OPT MODULE ") {
                if !init { return Err("MT module before startup"); }
                let mut parts = summary.split_ascii_whitespace();
                let module = parts.next().ok_or("missing module name")?;
                let enabled = parts.next().ok_or("missing module status")?;
                if enabled=="enabled=0" { continue; }
                let installed = parts.next();
                let hooks = parts.next().and_then(|s|s.strip_prefix("hooks_ok="))
                    .and_then(|n| n.parse::<u32>().ok());
                if enabled!="enabled=1" || installed!=Some("installed=1") ||
                    parts.next()!=Some("hooks_failed=0") {
                    return Err("incomplete enabled MT module");
                }
                if module.eq_ignore_ascii_case("distmatrix") && hooks.is_some_and(|n|n>0) {
                    distance=true;
                }
            }
        }
        Ok(init && distance)
    }

    impl Runtime {
        pub(crate) fn launch(exe:&Path, isolated:&Path) -> Check<Self> {
            let folder = exe.parent().ok_or("missing Steam directory")?;
            ordinary_file(exe)?;
            ordinary_dir(isolated)?;
            if !exe.file_name().is_some_and(|name| name.eq_ignore_ascii_case("stellaris.exe")) || !folder.to_string_lossy().replace('/',"\\")
                .to_ascii_lowercase().ends_with("\\steamapps\\common\\stellaris") {
                return Err("expected Steam library steamapps/common/Stellaris/stellaris.exe");
            }
            let settings=folder.join("launcher-settings.json");
            ordinary_file(&settings)?;
            let config=fs::read_to_string(&settings).map_err(|_| "cannot read game version")?;
            let compact:String=config.chars().filter(|c| !c.is_ascii_whitespace()).collect();
            if !compact.contains("\"rawVersion\":\"v4.6.2\"") ||
                !compact.contains("\"gameId\":\"stellaris\"") {
                return Err("expected Stellaris 4.6.2 launcher settings");
            }
            for file in ["version.dll","stellaris_mt.ini"] {
                ordinary_file(&folder.join(file)).map_err(|_| "requires preinstalled Win64 TrueMultiThreadingStellaris v1.2.0")?;
            }
            for file in ["dlc_load.json","mod/sihai.mod","commands_at_date.txt"] {
                ordinary_file(&isolated.join(file))?;
            }
            if isolated.join("logs").try_exists().map_err(|_| "profile log check failed")? {
                return Err("expected unused profile");
            }
            let log=folder.join("stellaris_mt.log");
            match log.symlink_metadata() {
                Ok(_) => ordinary_file(&log)?,
                Err(e) if e.kind()==ErrorKind::NotFound => (),
                _ => return Err("MT log not accessible"),
            }
            if processes()? { return Err("exit the existing game first"); }
            crate::profile::stage_difficulty(folder,isolated)?;
            let mut arg=std::ffi::OsString::from("-userdir=");
            arg.push(isolated);
            let started=SystemTime::now();
            let game=Command::new(exe).current_dir(folder).arg(arg).arg("-windowed")
                .stdin(Stdio::null()).spawn().map_err(|_| "Steam game launch failed")?;
            eprintln!("《群星》已启动，进程号 {}。请等待四海运行确认。",game.id());
            Ok(Self{game,log,started,confirmed:false})
        }
        pub(crate) fn exited(&mut self) -> Check<bool> {
            Ok(self.game.try_wait().map_err(|_| "cannot query game")?.is_some())
        }
        pub(crate) fn ready(&mut self) -> Check<bool> {
            if self.exited()? { return Err("direct child exited"); }
            let info = match self.log.symlink_metadata() {
                Ok(m) => m,
                Err(e) if e.kind()==ErrorKind::NotFound && !self.confirmed => return Ok(false),
                _ => return Err("MT log missing"),
            };
            ordinary_file(&self.log)?;
            if info.modified().map_err(|_|"missing MT clock")? < self.started { return Ok(false); }
            let mut data=Vec::new();
            fs::File::open(&self.log).map_err(|_| "cannot open MT log")?
                .take(2*1024*1024+1).read_to_end(&mut data).map_err(|_| "cannot read MT log")?;
            if data.len()>2*1024*1024 { return Err("MT log exceeds verification limit"); }
            let end=data.iter().rposition(|b| *b==b'\n').map_or(0,|i|i+1);
            let valid=evidence(&String::from_utf8_lossy(&data[..end]),self.game.id())?;
            if valid && !self.confirmed { eprintln!("已确认本次游戏加载了 Windows 多线程插件。"); }
            self.confirmed=valid;
            Ok(valid && !self.exited()?)
        }
        pub(crate) fn wait(mut self) -> Check<&'static str> {
            let status=self.game.wait().map_err(|_|"could not reap game child")?;
            if status.success() { eprintln!("《群星》已正常退出。"); }
            else { eprintln!("《群星》退出异常。诊断信息　{status}"); }
            if !status.success() { return Err("game process failed"); }
            if !self.confirmed { return Err("Win64 MT identity not confirmed at exit"); }
            Ok("win64-mt")
        }
    }
}
