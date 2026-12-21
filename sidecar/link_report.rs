//! Optional offline reading of a single, explicitly selected session log.
//! No game startup, settings, save access, file writes, or raw lines on stdout.
use super::{profile, schedule::date, ticket, Ticket};
use std::{collections::{BTreeSet,VecDeque}, fs::File, io::{BufRead,BufReader,Read}, path::Path};

type Result<T> = std::result::Result<T,&'static str>;
struct Request {
    month: (u32,u32),
    id: Ticket,
    waiting: bool,
    missed: bool,
    ack: Option<u32>,
    probe: bool,
    returned: bool,
    frame: bool,
    ended: bool,
    imported: bool,
    overdue: bool,
}

#[derive(Default)]
struct Summary {
    request: Option<Request>,
    messages: VecDeque<String>,
    requests: usize, confirmed: usize, waits: usize, misses: usize, late: usize,
    imports: usize, unpaired: usize, expired: usize, interrupted: usize, gaps: usize,
    probes: usize, incomplete: usize, rejected: usize, overdue: usize,
    probe_quarters: usize, returns: usize, on_29: usize, overdue_30: usize,
    // A resumed campaign can lack a version banner. Accept both calendars
    // there, but never count both reads of a single request as deliveries.
    extended: Option<bool>,
    seen: BTreeSet<((u32,u32),Ticket)>,
    previous: Option<u32>,
    last_ack: Option<(u32,u32,u32)>,
    last_import: Option<(u32,u32,u32)>,
}

impl Summary {
    fn note(&mut self,(y,m):(u32,u32),text:&str) {
        if self.messages.len()>=8 { self.messages.pop_front(); }
        self.messages.push_back(format!("{y}.{m:02}　{text}"));
    }
    fn close(&mut self, load:bool, end:bool) {
        let Some(r)=self.request.take() else {return};
        if r.probe {
            if !r.returned && matches!(r.month.1,2|5|8|11) {
                self.note(r.month,"通道检查尚无回执，该检查不下发建议");
            }
            return;
        }
        if r.overdue {
            self.incomplete+=1;
            return;
        }
        let batch=r.ack.is_some() && matches!(r.month.1,2|5|8|11) && !r.imported;
        if r.ack.is_some() && !batch { return; }
        if load {
            self.interrupted+=1;
            self.note(r.month,"读档中断，旧记录单列");
        } else if batch {
            self.incomplete+=1;
            self.note(r.month,if !r.ended {"未看到完整季度报送"} else if end {
                "日志结束前未看到导入，无法判断游戏是否已到接收期限"
            } else {"未见该季度的导入回执"});
        } else if end && !r.missed {
            self.note(r.month,"末条请求仍待确认，不能判断之后是否恢复");
        } else {
            self.unpaired+=1;
            self.note(r.month,if r.missed {"21 日仍未确认"} else {"有请求，未看到对应确认"});
        }
    }
    fn observe(&mut self,line:&str) -> Result<()> {
        let Some((prefix,body))=line.split_once(". SIHAI") else { return Ok(()) };
        let prefix=prefix.replace('\\',"/");
        let version=body.strip_prefix(" START ").and_then(|v|v.strip_suffix(" single player"));
        if (body=="43 RESUME" || version.is_some()) && prefix.contains("] Log effect, file: events/sihai_start.txt line: ") {
            self.close(true,false);
            if let Some(version)=version {
                self.extended=version.split_once('.').and_then(|(major,rest)|{
                    let (minor,_)=rest.split_once('.')?;
                    Some((major.parse::<u32>().ok()?,minor.parse::<u32>().ok()?) >= (0,70))
                });
            }
            self.previous=None;
            self.last_ack=None;
            self.last_import=None;
            return Ok(());
        }
        if body==" RUNTIME confirmation expired" && prefix.contains("] Log effect, file: events/sihai_start.txt line: ") {
            self.expired+=1; return Ok(());
        }
        // Placeholder lines can recur on both read days. They provide no
        // receipt evidence, and are deliberately absent from this allowlist.
        let Some((action,fields))=["40 PING","40 ACK","69 WAIT","69 MISS","65 PROBE","65 RETURN","39 BEGIN","39 END",
            "39_IMPORTED","68 OVERDUE"].into_iter().find_map(|k|body.strip_prefix(k)?.strip_prefix(' ').map(|f|(k,f)))
            else { return Ok(()) };
        let (y,m,d)=date(&prefix)?;
        let id=ticket(fields)?;
        let slot=(y,m);
        if !(1..=100000).contains(&y) || !(1..=12).contains(&m) {return Err("invalid month");}
        let runtime=prefix.contains("] Log effect, common/scripted_effects/sihai_runtime.txt:");
        let bridge=prefix.contains("] Log effect, common/scripted_effects/sihai_bridge.txt:");
        let file=prefix.ends_with(&format!("file: sihai40_{y}_{m}.txt line: 1"));
        if action=="40 PING" && d==2 && runtime {
            if !self.seen.insert((slot,id)) {return Err("duplicate request");}
            let n=y*12+m;
            let rewind=self.previous.is_some_and(|p|n<=p);
            self.close(rewind,false);
            if rewind {
                self.last_ack=None;
                self.last_import=None;
            } else if self.previous.is_some_and(|p|n>p+1) {
                self.gaps+=1;
                self.note(slot,"两次请求的日期不连续，不代表游戏实际跳月");
            }
            self.previous=Some(n);
            self.requests+=1;
            self.request=Some(Request{month:slot,id,waiting:false,missed:false,ack:None,probe:false,
                returned:false,frame:false,ended:false,imported:false,overdue:false});
            return Ok(());
        }
        let r=self.request.as_mut().filter(|r|r.id==id && r.month==slot).ok_or("unmatched request")?;
        if r.overdue {return Err("receipt after deadline");}
        let pending=r.ack.is_none() && !r.probe && !r.missed;
        let quarterly=matches!(m,2|5|8|11);
        let delivery=quarterly && (d==28 || d==29 && self.extended!=Some(false));
        let deadline=quarterly && (d==29 && self.extended!=Some(true) || d==30 && self.extended!=Some(false));
        match action {
            "69 WAIT" if runtime && pending && d==15 && !r.waiting => {r.waiting=true;self.waits+=1;}
            "69 MISS" if runtime && pending && d==21 => {r.missed=true;self.misses+=1;}
            "65 PROBE" if runtime && pending && file && (d==20 || d==14 && !r.waiting) => {
                r.probe=true;self.probes+=1;
                if quarterly {self.probe_quarters+=1;}
            }
            "65 RETURN" if delivery && r.probe && !r.returned
                && prefix.ends_with(&format!("] Log effect, file: sihai39_{y}_{m}.txt line: 1")) => {
                r.returned=true;
                self.returns+=1;
            }
            "40 ACK" if runtime && pending && file && (d==20 || d==14 && !r.waiting) => {
                r.ack=Some(d); self.confirmed+=1;self.last_ack=Some((y,m,d));
                if d==20 {self.late+=1;self.note(slot,"20 日收到确认");}
            }
            "39 BEGIN" if quarterly && bridge && file && r.ack==Some(d) && !r.frame => r.frame=true,
            "39 END" if quarterly && bridge && file && r.ack==Some(d) && r.frame && !r.ended => r.ended=true,
            "68 OVERDUE" if runtime && deadline && !r.imported && !r.probe && !r.missed
                && prefix.ends_with("file:  line: 1") => {
                r.overdue=true;
                self.overdue+=1;
                if d==30 {self.overdue_30+=1;}
                self.note(slot,&format!("游戏在 {d} 日仍未接收本批"));
            }
            "39_IMPORTED" if delivery && r.ended && !r.imported
                && prefix.split_once(&format!("] Log effect, file: sihai39_{y}_{m}.txt line: "))
                    .is_some_and(|(_,line)|line.parse::<u32>().is_ok_and(|n|n>0)) => {
                r.imported=true;self.imports+=1;self.last_import=Some((y,m,d));
                if d==29 {self.on_29+=1;self.note(slot,"29 日收到季度导入回执");}
            }
            _=>return Err("inconsistent observation"),
        }
        Ok(())
    }
}

pub(super) fn show(path:&Path) -> Result<()> {
    if path.file_name().and_then(|p|p.to_str())!=Some("game.log")
        || path.parent().and_then(Path::file_name).and_then(|p|p.to_str())!=Some("logs") {
        return Err("请从四海会话的 logs 文件夹选择 game.log");
    }
    profile::ordinary_file(path)?;
    let file=File::open(path).map_err(|_|"无法读取游戏日志")?;
    let before=file.metadata().map_err(|_|"无法检查日志")?;
    let modified=before.modified().map_err(|_|"无法确定日志时间")?;
    if before.len()>512*1024*1024 {return Err("日志超过 512 MiB");}
    let mut reader=BufReader::new(file);
    let mut line=Vec::new();
    let mut s=Summary::default();
    let mut bytes=0;
    while bytes<before.len() {
        line.clear();
        let n=reader.by_ref().take(1024*1024+1).read_until(b'\n',&mut line).map_err(|_|"读取失败")?;
        if n==0 || n>1024*1024 || !line.ends_with(b"\n") {return Err("日志行不完整，请在退出后重试");}
        bytes+=n as u64;
        if line.windows(5).any(|w|w==b"SIHAI") &&
            std::str::from_utf8(&line).map_or(true, |text| s.observe(text.trim_end()).is_err()) {
            s.rejected+=1;
        }
    }
    let after=reader.get_ref().metadata().map_err(|_|"无法核实日志")?;
    if bytes!=before.len() || after.len()!=bytes || after.modified().ok()!=Some(modified) {
        return Err("日志仍有变化，请退出游戏后再查看");
    }
    if s.requests==0 {return Err("没有找到本次四海的有效月度请求");}
    s.close(false,true);
    println!("四海 AI · 连接记录摘要（仅所选日志）");
    println!("请求 {}，确认 {}，后续未见确认 {}，请求日期有间隔 {} 次",s.requests,s.confirmed,s.unpaired,s.gaps);
    println!("过期提示 {}，读档中断 {}，通道检查 {}，无法配对或识别 {} 条",s.expired,s.interrupted,s.probes,s.rejected);
    println!("季度导入 {}，其中 29 日导入 {}，未见完整回执 {}",s.imports,s.on_29,s.incomplete);
    if s.probes>0 {
        println!("季度通道检查 {} 次，收到检查回执 {} 次。其他月份的检查无需回执。",s.probe_quarters,s.returns);
    }
    if s.overdue>0 {
        println!("到期仍未接收 {} 次（旧版 29 日 {} 次，新版 30 日 {} 次）",s.overdue,s.overdue-s.overdue_30,s.overdue_30);
    }
    if s.waits+s.late+s.misses>0 {
        println!("15 日待确认 {}，20 日确认 {}，21 日仍未确认 {}",s.waits,s.late,s.misses);
    }
    if let Some((y,m,d))=s.last_ack {println!("最近一次开局或读档后，最后确认 {y}.{m:02}.{d:02}");}
    else {println!("最近一次开局或读档后，未见确认");}
    if let Some((y,m,d))=s.last_import {println!("最近一次开局或读档后，最后导入 {y}.{m:02}.{d:02}");}
    else {println!("最近一次开局或读档后，未见季度导入");}
    for note in s.messages {println!("{note}");}
    println!("月度确认仅说明当月通信成功。季度导入还需独立回执，导入也不代表实际执行。");
    println!("缺行、读档和提前退出均可留下未确认记录。");
    Ok(())
}
