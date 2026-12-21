// The launcher supplies an empty private directory. No profile or save discovery.
use std::{
    fs::{self, OpenOptions},
    io::{Read, Write},
    path::Path,
};

type ResultOf<T> = Result<T, &'static str>;
pub(super) const VERSION: &str = "0.70.0";

// Each session is a new Stellaris userdir, independent of launcher language.
const SETTINGS: &[u8] = b"language=\"l_simp_chinese\"\ngraphics=\n{\n\tsize=\n\t{\n\t\tx=1280\n\t\ty=800\n\t}\n\tgui_scale=1.000000\n\trefreshRate=120\n\tfullScreen=no\n\tborderless=no\n\tdisplay_index=0\n\tvsync=yes\n}\nautosave=0\n";
const MODS: &[u8] = b"{\"disabled_dlcs\":[],\"enabled_mods\":[\"mod/sihai.mod\"]}\n";

// Only accept ordinary drive paths. canonicalize() adds the verbatim
// prefix on Windows; keep that representation out of the game's -userdir.
#[cfg(windows)]
fn drive_path(path: &Path) -> ResultOf<String> {
    let text = path.to_str().ok_or("invalid UTF-16 path")?.replace('/', "\\");
    let bytes = text.as_bytes();
    if bytes.len() < 3 || !bytes[0].is_ascii_alphabetic() || &bytes[1..3] != b":\\"
        || !path.is_absolute() {
        return Err("expected an absolute local drive path");
    }
    for part in text[3..].trim_end_matches('\\').split('\\') {
        if text.len() == 3 { break; }
        let base = part.split('.').next().unwrap_or("").trim_end().to_ascii_uppercase();
        if part.is_empty() || part.ends_with('.') || part.ends_with(' ')
            || part.chars().any(|c| c.is_control() || ":*?\"<>|".contains(c))
            || matches!(base.as_str(), "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$")
            || ["COM","LPT"].iter().any(|prefix| base.strip_prefix(*prefix)
                .is_some_and(|n| !n.is_empty() && n.chars().all(|c| c.is_ascii_digit() || "¹²³".contains(c)))) {
            return Err("ambiguous Windows path component");
        }
    }
    Ok(text)
}

#[cfg(windows)]
fn windows_path(path: &Path, directory: bool) -> ResultOf<()> {
    use std::os::windows::fs::MetadataExt;
    let expected = drive_path(path)?;
    // Inspect parents first, before any lookup below a junction.
    for component in path.ancestors().collect::<Vec<_>>().into_iter().rev() {
        let info = component.symlink_metadata().map_err(|_| "missing path component")?;
        let want_dir = directory || component != path;
        if info.file_attributes() & 0x400 != 0 ||
            (if want_dir { !info.is_dir() } else { !info.is_file() }) {
            return Err("redirected or unexpected path component");
        }
    }
    let canonical = path.canonicalize().map_err(|_| "cannot resolve Windows path")?;
    let raw = canonical.to_str().ok_or("invalid resolved path")?;
    let normal = raw.strip_prefix(r"\\?\").unwrap_or(raw);
    if !normal.trim_end_matches('\\').eq_ignore_ascii_case(expected.trim_end_matches('\\')) {
        return Err("aliased Windows path");
    }
    Ok(())
}

pub(super) fn ordinary_dir(path: &Path) -> ResultOf<()> {
    #[cfg(windows)]
    windows_path(path,true)?;
    #[cfg(not(windows))]
    if !path.is_absolute() || path.canonicalize().ok().as_deref() != Some(path)
        || !path.symlink_metadata().map_err(|_| "missing directory")?.is_dir()
    {
        return Err("expected an absolute, unaliased directory");
    }
    Ok(())
}

pub(super) fn ordinary_file(path: &Path) -> ResultOf<()> {
    #[cfg(windows)]
    windows_path(path,false)?;
    #[cfg(not(windows))]
    if !path.symlink_metadata().map_err(|_| "missing file")?.is_file()
        || path.canonicalize().ok().as_deref() != Some(path) {
        return Err("expected a regular isolated file");
    }
    Ok(())
}

fn protected(dir: &Path) -> bool {
    dir.components().any(|part| {
        let s = part.as_os_str().to_string_lossy();
        ["Paradox Interactive", "save games", "userdata", "steamapps"].iter()
            .any(|blocked| s.eq_ignore_ascii_case(blocked))
    })
}

#[cfg(not(windows))]
pub(super) fn preflight(source: &Path, root: &Path) -> ResultOf<()> {
    if protected(source) || protected(root) || source.starts_with(root)
        || root.starts_with(source.join("mod")) {
        return Err("unsafe source or profile location");
    }
    ordinary_dir(source)?;
    ordinary_dir(root.parent().ok_or("missing profile parent")?)
}

#[cfg(windows)]
pub(super) fn preflight(source: &Path, root: &Path) -> ResultOf<()> {
    let src = drive_path(source)?.trim_end_matches('\\').to_ascii_lowercase();
    let dst = drive_path(root)?.trim_end_matches('\\').to_ascii_lowercase();
    let content = format!("{src}\\mod");
    if protected(source) || protected(root) || src == dst || src.starts_with(&format!("{dst}\\"))
        || dst == content || dst.starts_with(&format!("{content}\\")) {
        return Err("unsafe source or profile location");
    }
    ordinary_dir(source)?;
    ordinary_dir(root.parent().ok_or("missing profile parent")?)
}

fn read_source(path: &Path) -> ResultOf<Vec<u8>> {
    ordinary_dir(path.parent().ok_or("invalid source path")?)?;
    #[cfg(windows)]
    ordinary_file(path)?;
    let info = path.symlink_metadata().map_err(|_| "missing playtest input")?;
    if !info.is_file() || info.len() == 0 || info.len() > 4 * 1024 * 1024 {
        return Err("invalid playtest file");
    }
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(target_os = "macos")]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(0x100); // Darwin O_NOFOLLOW
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        options.custom_flags(0x00200000).share_mode(1); // OPEN_REPARSE_POINT, share reads only
    }
    let file = options.open(path).map_err(|_| "cannot open playtest input")?;
    let current = file.metadata().map_err(|_| "cannot identify playtest input")?;
    #[cfg(windows)]
    {
        single_link(&file)?;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if current.nlink() != 1 || info.dev() != current.dev() || info.ino() != current.ino() {
            return Err("linked or replaced playtest input");
        }
    }
    if !current.is_file() || current.len() != info.len() {
        return Err("playtest input changed");
    }
    let mut bytes = Vec::new();
    file.take(info.len() + 1).read_to_end(&mut bytes).map_err(|_| "cannot read playtest input")?;
    let text = std::str::from_utf8(&bytes).map_err(|_| "expected UTF-8 game text")?;
    if bytes.len() as u64 != info.len() || text.contains('\0') || text.trim().is_empty() {
        return Err("truncated or invalid game text");
    }
    Ok(bytes)
}

fn create(path: &Path, bytes: &[u8]) -> ResultOf<()> {
    ordinary_dir(path.parent().ok_or("invalid output path")?)?;
    let mut output = OpenOptions::new().create_new(true).write(true).open(path)
        .map_err(|_| "profile output unavailable or already exists")?;
    output.write_all(bytes).and_then(|_| output.sync_all()).map_err(|_| "profile write failed")
}

// Use a handle query on stable Rust. Query failure is not evidence of a single link.
#[cfg(windows)]
fn single_link(file: &fs::File) -> ResultOf<()> {
    use std::os::windows::io::{AsRawHandle, RawHandle};
    #[repr(C)]
    #[derive(Default)]
    struct ByHandleInfo {
        attributes: u32,
        times: [u32; 6], // three FILETIMEs
        volume: u32,
        size: [u32; 2],
        links: u32,
        index: [u32; 2],
    }
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetFileInformationByHandle(handle: RawHandle, info: *mut ByHandleInfo) -> i32;
    }
    let mut info = ByHandleInfo::default();
    // SAFETY: live borrowed handle, writable BY_HANDLE_FILE_INFORMATION for the call.
    let ok = unsafe { GetFileInformationByHandle(file.as_raw_handle(), &mut info) };
    if ok == 0 || info.links != 1 || info.attributes & 0x400 != 0 {
        return Err("linked, redirected or unverifiable input");
    }
    Ok(())
}

fn save_info(file: &fs::File) -> ResultOf<fs::Metadata> {
    let meta = file.metadata().map_err(|_| "cannot identify save copy")?;
    if !meta.is_file() { return Err("expected a regular file"); }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if meta.nlink() != 1 { return Err("linked save copy"); }
    }
    #[cfg(windows)]
    single_link(file)?;
    Ok(meta)
}

// Explicit resume only, after prepare() in a new session directly under the
// unpacked package. The player supplies a disposable non-Ironman solo copy.
// Do not enumerate saves or interpret their contents as strategic observations.
pub(super) fn stage_save(path: &Path, root: &Path) -> ResultOf<()> {
    let source = root.parent().ok_or("missing package directory")?;
    let import = source.join("import");
    let expected = import.join("continue.sav");
    if protected(root) || path != expected || root == import {
        return Err("expected the package's import/continue.sav copy");
    }
    ordinary_dir(root)?;
    ordinary_dir(&import)?;
    ordinary_file(&expected)?;
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(target_os = "macos")]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(0x100); // O_NOFOLLOW
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        options.custom_flags(0x00200000).share_mode(1);
    }
    let input = options.open(&expected).map_err(|_| "cannot open isolated save copy")?;
    let before = save_info(&input)?;
    let size = before.len();
    if size == 0 || size > 2 * 1024 * 1024 * 1024 {
        return Err("empty save or larger than 2 GiB");
    }
    let modified = before.modified().map_err(|_| "missing save timestamp")?;
    let saves = root.join("save games");
    let campaign = saves.join("Sihai");
    for dir in [&saves, &campaign] {
        fs::create_dir(dir).map_err(|_| "cannot reserve fresh campaign directory")?;
        ordinary_dir(dir)?;
    }
    let target = campaign.join("continue.sav");
    let mut out = OpenOptions::new().create_new(true).write(true).open(&target)
        .map_err(|_| "cannot reserve new campaign copy")?;
    let copied = std::io::copy(&mut (&input).take(size + 1), &mut out)
        .map_err(|_| "save copy incomplete")?;
    out.sync_all().map_err(|_| "save copy not flushed")?;
    let after = save_info(&input)?;
    if copied != size || after.len() != size || after.modified().ok() != Some(modified)
        || save_info(&out)?.len() != size {
        return Err("save changed or incomplete; discard this session");
    }
    drop(out);
    ordinary_file(&target)
}

#[cfg(windows)]
#[path = "menu.rs"]
mod menu;
#[cfg(windows)]
pub(super) use self::menu::menu_saves;

// This mode exposes only the campaigns in this copy of the Mac playtest.
// Never look up a personal Documents folder, enumerate campaigns or copy
// a save file. Only the userdir link created by this invocation is removed.
#[cfg(all(target_os="macos",target_arch="aarch64"))]
mod mac_menu {
    use super::{fs, ordinary_dir, protected, Path, ResultOf};
    use std::{os::unix::fs::{symlink, MetadataExt}, path::PathBuf};

    pub(crate) struct Link {
        path: PathBuf,
        target: PathBuf,
        identity: (u64,u64),
    }
    impl Link {
        pub(crate) fn detach(self) -> ResultOf<()> {
            ordinary_dir(self.path.parent().ok_or("missing playtest parent")?)?;
            let m = self.path.symlink_metadata().map_err(|_| "playtest link missing")?;
            if !m.is_symlink() || (m.dev(),m.ino()) != self.identity
                || fs::read_link(&self.path).ok().as_deref()!=Some(self.target.as_path()) {
                return Err("playtest link changed; left untouched");
            }
            fs::remove_file(&self.path).map_err(|_| "cannot disconnect playtest folder")
        }
    }
    pub(crate) fn menu_saves(root:&Path) -> ResultOf<Link> {
        let base=root.parent().ok_or("missing playtest package")?;
        ordinary_dir(base)?;
        ordinary_dir(root)?;
        if protected(base) { return Err("unsafe campaign location"); }
        let target=base.join("SihaiCampaigns");
        match fs::create_dir(&target) {
            Ok(()) => (),
            Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists => (),
            Err(_) => return Err("cannot create local campaign folder"),
        }
        ordinary_dir(&target)?;
        let path=root.join("save games");
        symlink(&target,&path).map_err(|_| "cannot attach local playtest campaigns")?;
        let m=path.symlink_metadata().map_err(|_| "cannot identify playtest link")?;
        if !m.is_symlink() || path.canonicalize().ok().as_deref()!=Some(target.as_path()) {
            return Err("cannot verify local campaign folder");
        }
        Ok(Link{path,target,identity:(m.dev(),m.ino())})
    }
}
#[cfg(all(target_os="macos",target_arch="aarch64"))]
pub(super) use self::mac_menu::menu_saves;

#[cfg(not(any(windows,all(target_os="macos",target_arch="aarch64"))))]
pub(super) struct MenuUnavailable;
#[cfg(not(any(windows,all(target_os="macos",target_arch="aarch64"))))]
impl MenuUnavailable {
    pub(super) fn detach(self) -> ResultOf<()> { Ok(()) }
}
#[cfg(not(any(windows,all(target_os="macos",target_arch="aarch64"))))]
pub(super) fn menu_saves(_: &Path) -> ResultOf<MenuUnavailable> {
    Err("unsupported menu platform")
}

// Only the package's fixed input names are accessed. Additional files (including
// Finder metadata, local settings, saves, logs and other mods) are never copied.
pub(super) fn prepare(source: &Path, root: &Path) -> Result<(), &'static str> {
    for dir in [source, root] {
        if protected(dir) {
            return Err("game or personal profile directory not permitted");
        }
        ordinary_dir(dir)?;
    }
    if source.starts_with(root) || root.starts_with(&source.join("mod"))
        || fs::read_dir(root).map_err(|_| "cannot inspect profile")?.next().is_some()
    {
        return Err("expected a new, empty profile outside game content");
    }
    ordinary_dir(&source.join("mod"))?;
    ordinary_dir(&source.join("mod/sihai"))?;
    let outer = read_source(&source.join("mod/sihai.mod"))?;
    let inner = read_source(&source.join("mod/sihai/descriptor.mod"))?;
    let descriptor = std::str::from_utf8(&inner).map_err(|_| "invalid descriptor")?;
    if !descriptor.starts_with(&format!("version=\"{VERSION}\"\n"))
        || descriptor.lines().any(|s| s.trim_start().starts_with("path"))
        || outer != format!("{}\npath=\"mod/sihai\"\n", descriptor.trim_end()).as_bytes()
    {
        return Err("unexpected source descriptor or version");
    }
    let mut files = Vec::new();
    for &(folder, stems) in SCRIPTS {
        for stem in stems.split_whitespace() {
            let name = if stem == "-" { "sihai.txt".to_owned() } else { format!("sihai_{stem}.txt") };
            let rel = format!("mod/sihai/{folder}/{name}");
            let bytes = read_source(&source.join(&rel))?;
            // Keep the legacy script-value definition in the source/archive
            // for old package readers. Exactly one rule will be staged, under
            // the stock filename, by stage_difficulty before spawning.
            if rel != "mod/sihai/common/script_values/sihai_difficulty.txt" {
                files.push((rel, bytes));
            }
        }
    }
    for lang in LANGUAGES.split_whitespace() {
        let rel = format!("mod/sihai/localisation/{lang}/sihai_l_{lang}.yml");
        let bytes = read_source(&source.join(&rel))?;
        if !bytes.starts_with(b"\xef\xbb\xbf") { return Err("invalid localisation header"); }
        files.push((rel, bytes));
    }
    // Create each component explicitly. Never reuse a preexisting profile subtree.
    let mut dirs = std::collections::BTreeSet::<&Path>::new();
    for (rel, _) in &files {
        dirs.extend(Path::new(rel).ancestors().skip(1).filter(|p| !p.as_os_str().is_empty()));
    }
    for rel in dirs {
        let dir = root.join(rel);
        ordinary_dir(dir.parent().ok_or("bad profile path")?)?;
        fs::create_dir(&dir).map_err(|_| "profile directory creation failed")?;
    }
    for (rel, bytes) in files { create(&root.join(rel), &bytes)?; }
    create(&root.join("mod/sihai/descriptor.mod"), &inner)?;
    create(&root.join("mod/sihai.mod"), &outer)?;
    create(&root.join("settings.txt"), SETTINGS)?;
    create(&root.join("dlc_load.json"), MODS)
}

// Both runtime paths call this only after checking their installed game.
// The only writes are new files within the private profile. Never distribute
// the generated copies or replace the installed originals.
pub(crate) fn stage_difficulty(game: &Path, root: &Path) -> ResultOf<()> {
    use crate::local_rules::{adjusted, PATHS};
    ordinary_dir(game)?;
    ordinary_dir(root)?;
    let base = game.join("common");
    let target = root.join("mod/sihai/common");
    ordinary_dir(&base)?;
    ordinary_dir(&target)?;
    if root.starts_with(game) || game.starts_with(root) || protected(root) {
        return Err("not an isolated rules destination");
    }
    let mut pending = Vec::new();
    for rel in PATHS {
        let bytes = read_source(&base.join(rel)).map_err(|_| {
            eprintln!("Cannot read local 4.6.2 rule: common/{rel}");
            "missing or incompatible installed difficulty input"
        })?;
        let (output, count) = adjusted(rel, &bytes).map_err(|reason| {
            eprintln!("Review local 4.6.2 rule: common/{rel}");
            reason
        })?;
        pending.push((rel, output, count));
    }
    let values = target.join("script_values");
    ordinary_dir(&values)?;
    if values.join("sihai_difficulty.txt").symlink_metadata().err().map(|e| e.kind())
            != Some(std::io::ErrorKind::NotFound) {
        return Err("unexpected second difficulty definition");
    }
    for rel in ["situations", "inline_scripts", "inline_scripts/situations"] {
        let dir = target.join(rel);
        ordinary_dir(dir.parent().ok_or("bad rule path")?)?;
        fs::create_dir(&dir).map_err(|_| "difficulty directory must be new")?;
    }
    for (rel, output, count) in pending {
        create(&target.join(rel), &output)?;
        eprintln!("Staged common/{rel}: {count} local rule changes");
    }
    Ok(())
}

const LANGUAGES: &str = "braz_por english french german japanese korean polish russian simp_chinese spanish";
const SCRIPTS: &[(&str, &str)] = &[
    ("common/ai_budget", "- frontier strategy refit settlement dispatch capacity materials context plan landscape funding capital defense"),
    ("common/ai_espionage/operations", "-"),
    ("common/ai_espionage/spynetworks", "-"),
    ("common/decisions", "journal inbox"),
    ("common/defines", "concentration"),
    ("common/economic_plans", "- materials"),
    ("common/game_rules", "war"),
    ("common/message_types", "warning grievance peace start dispatch upgrade player envoy"),
    ("common/on_actions", "- outcome aid development strategy refit projects solidarity encounters campaign peace settlement service bonds dispatch survey council capacity stakes materials investment accord plan journal orders player age"),
    ("common/opinion_modifiers", "player"),
    ("common/script_values", "forecast difficulty"),
    ("common/scripted_effects", "- workforce collective estimate sortie shelter local aid warning frontier grievance development bridge runtime status bulletin arsenal strategy interrupt trend projects solidarity reciprocity encounters campaign peace settlement minerals calibration service cabinet bonds outlook dispatch survey council capacity stakes employment materials account extraction context attention accord reputation plan orders ledger player industry safeguard source market memory envoy adaptation intelligence supply age field incident passage vigilance quotes capital containment mandate screen military choice refit"),
    ("common/scripted_triggers", "- workforce collective estimate sortie shelter local aid warning frontier grievance development bulletin arsenal strategy response refit trend relief hazard projects solidarity reciprocity encounters campaign peace settlement minerals calibration service cabinet yard bonds dispatch survey council capacity external stakes employment materials account prerequisites extraction context attention accord reputation plan journal orders landscape player safeguard source market memory security line envoy adaptation network intelligence supply age field funding passage vigilance quotes capital observer containment mandate screen choice"),
    ("common/static_modifiers", "difficulty status"),
    ("events", "- outcome workforce shelter local aid warning frontier grievance development bulletin arsenal strategy response refit relief projects solidarity reciprocity encounters campaign peace settlement minerals start service cabinet yard bonds dispatch survey council capacity external stakes materials extraction investment context accord plan journal upgrade orders landscape player safeguard security line envoy intelligence supply age field reply passage vigilance attack quotes inbox screen choice"),
];
