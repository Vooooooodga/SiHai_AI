// The launcher supplies an empty private directory. No profile or save discovery.
use std::{
    fs::{self, OpenOptions},
    io::{Read, Write},
    path::Path,
};

type ResultOf<T> = Result<T, &'static str>;

const SETTINGS: &[u8] = b"graphics=\n{\n\tsize=\n\t{\n\t\tx=1280\n\t\ty=800\n\t}\n\tgui_scale=1.000000\n\trefreshRate=120\n\tfullScreen=no\n\tborderless=no\n\tdisplay_index=0\n\tvsync=yes\n}\nautosave=0\n";
const MODS: &[u8] = b"{\"disabled_dlcs\":[],\"enabled_mods\":[\"mod/sihai.mod\"]}\n";

fn ordinary_dir(path: &Path) -> ResultOf<()> {
    if !path.is_absolute() || path.canonicalize().ok().as_deref() != Some(path)
        || !path.symlink_metadata().map_err(|_| "missing directory")?.is_dir()
    {
        return Err("expected an absolute, unaliased directory");
    }
    Ok(())
}

fn read_source(path: &Path) -> ResultOf<Vec<u8>> {
    ordinary_dir(path.parent().ok_or("invalid source path")?)?;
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
    let file = options.open(path).map_err(|_| "cannot open playtest input")?;
    let current = file.metadata().map_err(|_| "cannot identify playtest input")?;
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

// Only the package's fixed input names are accessed. Additional files (including
// Finder metadata, local settings, saves, logs and other mods) are never copied.
pub(super) fn prepare(source: &Path, root: &Path) -> Result<(), &'static str> {
    for dir in [source, root] {
        if dir.components().any(|part| {
            let s = part.as_os_str().to_string_lossy();
            ["Paradox Interactive", "save games", "userdata", "steamapps"].iter()
                .any(|blocked| s.eq_ignore_ascii_case(blocked))
        }) {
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
    if !descriptor.starts_with("version=\"0.41.0\"\n")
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
            files.push((rel, bytes));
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
    ("common/on_actions", "- aid development strategy refit projects solidarity encounters campaign peace settlement service bonds dispatch survey council capacity stakes materials investment accord plan journal orders player age"),
    ("common/opinion_modifiers", "player"),
    ("common/script_values", "forecast difficulty"),
    ("common/scripted_effects", "- workforce collective estimate sortie shelter local aid warning frontier grievance development bridge runtime bulletin arsenal strategy interrupt trend projects solidarity reciprocity encounters campaign peace settlement minerals calibration service cabinet bonds outlook dispatch survey council capacity stakes employment materials account extraction context attention accord reputation plan orders ledger player industry safeguard source market memory envoy adaptation intelligence supply age field incident passage vigilance quotes capital containment mandate screen military choice"),
    ("common/scripted_triggers", "- workforce collective estimate sortie shelter local aid warning frontier grievance development bulletin arsenal strategy response refit trend relief hazard projects solidarity reciprocity encounters campaign peace settlement minerals calibration service cabinet yard bonds dispatch survey council capacity external stakes employment materials account prerequisites extraction context attention accord reputation plan journal orders landscape player safeguard source market memory security line envoy adaptation network intelligence supply age field funding passage vigilance quotes capital observer containment mandate screen choice"),
    ("common/static_modifiers", "difficulty"),
    ("events", "- workforce shelter local aid warning frontier grievance development bulletin arsenal strategy response refit relief projects solidarity reciprocity encounters campaign peace settlement minerals start service cabinet yard bonds dispatch survey council capacity external stakes materials extraction investment context accord plan journal upgrade orders landscape player safeguard security line envoy intelligence supply age field reply passage vigilance attack quotes inbox screen choice"),
];
