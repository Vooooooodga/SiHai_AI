//! Windows player mode only. Let Stellaris itself present its local campaigns.
//! The coordinator never enumerates the save tree or opens a save in this mode.
use super::{ordinary_dir, protected, ResultOf};
use std::{
    ffi::OsString,
    fs,
    os::windows::{
        ffi::{OsStrExt, OsStringExt},
        process::CommandExt,
    },
    path::{Path, PathBuf},
    process::Command,
};

#[link(name = "shell32")]
extern "system" {
    fn SHGetFolderPathW(hwnd: usize, folder: i32, token: usize, flags: u32, path: *mut u16) -> i32;
}
#[link(name = "kernel32")]
extern "system" {
    fn GetDriveTypeW(root: *const u16) -> u32;
    fn GetVolumeInformationW(
        root: *const u16,
        label: *mut u16,
        max_label: u32,
        serial: *mut u32,
        max_component: *mut u32,
        flags: *mut u32,
        fs_name: *mut u16,
        max_name: u32,
    ) -> i32;
}

fn local_ntfs(dir: &Path) -> ResultOf<()> {
    let drive = dir.ancestors().last().ok_or("missing drive")?;
    super::drive_path(drive)?;
    let name: Vec<u16> = drive.as_os_str().encode_wide().chain([0]).collect();
    let mut kind = [0u16; 32];
    // SAFETY: terminated drive root, writable file-system name buffer,
    // all unwanted output fields are optional and null.
    let ok = unsafe {
        use std::ptr::null_mut;
        GetDriveTypeW(name.as_ptr()) == 3
            && GetVolumeInformationW(
                name.as_ptr(),
                null_mut(),
                0,
                null_mut(),
                null_mut(),
                null_mut(),
                kind.as_mut_ptr(),
                kind.len() as u32,
            ) != 0
    };
    if !ok || !kind.starts_with(&[78, 84, 70, 83, 0]) {
        return Err("menu mode needs local fixed NTFS drives");
    }
    Ok(())
}

fn local_saves() -> ResultOf<PathBuf> {
    let mut buf = [0u16; 260];
    // SAFETY: CSIDL_PERSONAL, current user, no creation or redirection.
    // SHGetFolderPathW writes a terminated string into MAX_PATH characters.
    if unsafe { SHGetFolderPathW(0, 5, 0, 0, buf.as_mut_ptr()) } != 0 {
        return Err("cannot locate Windows Documents");
    }
    let n = buf
        .iter()
        .position(|&x| x == 0)
        .ok_or("invalid Documents path")?;
    let mut path = PathBuf::from(OsString::from_wide(&buf[..n]));
    if path.components().any(|p| {
        p.as_os_str()
            .to_string_lossy()
            .to_ascii_lowercase()
            .starts_with("onedrive")
    }) {
        return Err("OneDrive saves not supported by menu mode");
    }
    local_ntfs(&path)?;
    ordinary_dir(&path)?;
    for part in ["Paradox Interactive", "Stellaris", "save games"] {
        path.push(part);
        // A first-time player may have no local saves. Create empty folders
        // only, one component at a time. Never replace an existing entry.
        match path.symlink_metadata() {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
                fs::create_dir(&path).map_err(|_| "cannot create local game save directory")?
            }
            _ => {}
        }
        ordinary_dir(&path)?;
    }
    Ok(path)
}

pub(crate) struct MenuSaves {
    link: PathBuf,
    target: PathBuf,
    active: bool,
}
impl MenuSaves {
    fn validate(&self) -> ResultOf<()> {
        use std::os::windows::fs::MetadataExt;
        ordinary_dir(self.link.parent().ok_or("missing profile")?)?;
        let attr = self
            .link
            .symlink_metadata()
            .map_err(|_| "save junction disappeared")?
            .file_attributes();
        if attr & 0x410 != 0x410 || self.link.canonicalize().ok().as_ref() != Some(&self.target) {
            return Err("unexpected save junction; leaving the directory untouched");
        }
        Ok(())
    }
    pub(crate) fn detach(mut self) -> ResultOf<()> {
        self.active = false;
        self.unlink()
    }
    fn unlink(&self) -> ResultOf<()> {
        self.validate()?;
        // RemoveDirectoryW removes the junction itself. Never recurse into it.
        fs::remove_dir(&self.link).map_err(|_| "cannot detach the menu save junction")
    }
}
impl Drop for MenuSaves {
    fn drop(&mut self) {
        if self.active && self.unlink().is_err() {
            eprintln!("Save junction cleanup unconfirmed. Do not remove the session tree.");
        }
    }
}

pub(crate) fn menu_saves(profile: &Path) -> ResultOf<MenuSaves> {
    if protected(profile) {
        return Err("invalid menu profile");
    }
    ordinary_dir(profile)?;
    local_ntfs(profile)?;
    let link = profile.join("save games");
    if !matches!(link.symlink_metadata(), Err(e) if e.kind()==std::io::ErrorKind::NotFound) {
        return Err("expected an unused menu save location");
    }
    let dir = local_saves()?;
    let target = dir
        .canonicalize()
        .map_err(|_| "cannot resolve the local save directory")?;
    let system = PathBuf::from(std::env::var_os("SystemRoot").ok_or("missing SystemRoot")?);
    if !system.is_absolute() {
        return Err("absolute Windows path required");
    }
    // Constant command, fixed new relative link name. No expansion of a
    // package path or selected save name. Delayed expansion supplies the
    // verified directory as one operand, including spaces or percent signs.
    let result = Command::new(system.join(r"System32\cmd.exe"))
        .current_dir(profile)
        .env("SIHAI_LOCAL_CAMPAIGNS", &dir)
        .raw_arg(r#"/d /q /v:on /c mklink /J "save games" "!SIHAI_LOCAL_CAMPAIGNS!""#)
        .output()
        .map_err(|_| "cannot invoke the Windows directory junction command")?;
    if !result.status.success() {
        return Err("menu save junction failed; no game launched");
    }
    let guard = MenuSaves {
        link,
        target,
        active: true,
    };
    guard.validate()?;
    Ok(guard)
}
