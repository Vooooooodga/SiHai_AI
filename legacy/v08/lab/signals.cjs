"use strict";
// L3, one observer + supplier / one recurring question. No hidden world-state input.
const Signals=((Info)=>{
  const day=x=>Number.isSafeInteger(x)&&x>=0;
  const id=x=>typeof x==="string"&&/^[a-zA-Z][A-Za-z0-9_-]{0,47}$/.test(x);
  const copy=x=>JSON.parse(JSON.stringify(x));
  const check=x=>{if(!x)throw Error("invalid observer snapshot")};
  const logit=p=>Math.log(p/(1-p));
  const logistic=x=>1/(1+Math.exp(-x));
  const ageLimit=1440, capacity=32, maxHops=6;
  const channels={witness:.96,public:.82,network:.92};
  function forward(packet,via,to){
    check(packet.visible===true&&packet.path.at(-1)===via&&id(to)&&!packet.path.includes(to)&&packet.path.length<maxHops+2);
    return {...packet,path:[...packet.path,to]};
  }
  function add(book,m,s){
    if(!m||m.visible!==true)return "unseen";
    if(m.about!==s.partner||m.topic!=="supply")return "unrelated";
    if(m.lineage!==true || !id(m.root) || !id(m.source) || !id(m.basis))return "unverified";
    if(!Array.isArray(m.path)||m.path.length<2||m.path.length>maxHops+2||
       !m.path.every(idSafe=>id(idSafe))||m.path[0]!==m.source||m.path.at(-1)!==s.owner||
       new Set(m.path).size!==m.path.length)return "path";
    if(!Object.hasOwn(channels,m.channel)||!["bad","good","withdraw"].includes(m.claim)||
       !day(m.revision)||!day(m.observed)||!day(m.issued)||m.issued<m.observed||m.issued>s.day)return "invalid";
    if(s.day-m.observed>=ageLimit)return "expired";
    const i=book.findIndex(x=>x.root===m.root);
    const old=book[i],hops=m.path.length-2;
    if(old){
      if(old.source!==m.source || old.observed!==m.observed || old.basis!==m.basis ||
         old.channel!==m.channel)return "identity_conflict";
      if(m.revision<old.revision)return "stale";
      if(m.revision===old.revision){
        if(m.claim!==old.claim||old.frozen){
          old.frozen=true;return "disputed";
        }
        if(hops>=old.hops)return "echo";
      }
      if(m.revision>old.revision&&m.issued<=old.issued)return "stale";
    }
    if(!old&&book.length>=capacity)return "capacity";
    const item={root:m.root,source:m.source,basis:m.basis,channel:m.channel,
       observed:m.observed,issued:m.issued,revision:m.revision,claim:m.claim,hops,frozen:false};
    if(i===-1)book.push(item);else book[i]=item;
    if(item.claim==="withdraw")return "withdrawn";
    return !old?"accepted":m.revision===old.revision?"shorter_path":"corrected";
  }
  function infer(s,prior,c){
    // Discount the log likelihood, not the observation date. A copy never renews it.
    const candidates=[];
    for(const r of s.book){
      if(r.frozen||r.claim==="withdraw")continue;
      const quality=r.channel==="public"?c.publicQuality:r.channel==="network"?s.quality:channels.witness;
      const bias=r.channel==="public"?c.disguise:0;
      const t=quality*(1-bias),u=(1-quality)*(1-bias);
      const yes=r.claim==="bad"?t:1-t, no=r.claim==="bad"?u:1-u;
      const score=Math.log(Math.max(.001,yes)/Math.max(.001,no))*
            Math.pow(.75,r.hops)*Math.pow(.5,(s.day-r.observed)/s.halfLife);
      if(Math.abs(score)>1e-12)candidates.push({...r,score});
    }
    // Use at most one item per known common cause and per source.
    // Ties use source-neutral identifiers, not the polarity of the evidence.
    const used=new Set(),causes=new Set(),kept=[],correlated=[];
    const signs=new Map();
    for(const e of candidates) signs.set(e.basis,(signs.get(e.basis)||0)|(e.score>0?1:2));
    candidates.sort((a,b)=>Math.abs(b.score)-Math.abs(a.score)||(a.root<b.root?-1:1));
    for(const e of candidates){
      if(signs.get(e.basis)===3||used.has(e.source)||causes.has(e.basis)){correlated.push(e.root);continue}
      used.add(e.source);causes.add(e.basis);kept.push(e)
    }
    const delta=kept.reduce((n,x)=>n+x.score,0);
    return {p:logistic(logit(prior)+Math.min(7,Math.max(-7,delta))),kept,correlated};
  }
  const fresh=()=>({lastTarget:null,lastSame:null,rejectedAt:null,rejections:0,pendingID:null,lastSent:null});
  // Only a confirmed receipt starts or changes a timer, never a recommendation.
  function receipt(s,event){
    if(!event||event.confirmed!==true)return "unconfirmed";
    if(!["inquiry","offer","covert"].includes(event.kind)||!id(event.token)||
       event.actor!==s.owner||event.target!==(event.kind==="inquiry"?s.third:s.partner))return "wrong_party";
    const b=s.logs[event.kind];
    if(event.result==="sent"){
      if(b.pendingID!==null||s.day<s.next||b.lastSent===event.token)return "duplicate_or_busy";
      b.lastTarget=b.lastSame=s.day;b.pendingID=event.token;b.lastSent=event.token;
      s.next=s.day+30;return "recorded";
    }
    if(event.token!==b.pendingID)return "unmatched";
    if(!["answered","refused","timeout"].includes(event.result))return "invalid_receipt";
    b.pendingID=null;
    if(event.result==="refused"){b.rejections=Math.min(3,b.rejections+1);b.rejectedAt=s.day}
    if(event.result==="answered"){b.rejections=0;b.rejectedAt=null}
    return event.result
  }
  function step(prev,frame,policy,batch={},third="C"){
    const skip=(status,state=null)=>({status,state,choice:null});
    if(frame?.controller!=="ai"||frame.playerOwned!==false)return skip("excluded");
    if(prev&&(prev.owner!==frame.owner||prev.partner!==frame.partner||prev.third!==third))return skip("wrong_scope");
    try{
      const now=frame.day;
      check(day(now)&&[frame.owner,frame.partner,third].every(id)&&new Set([frame.owner,frame.partner,third]).size===3);
      if(prev&&prev.day>=now)return skip("old_frame",prev);
      const subject=frame.contacts.find(x=>x.id===frame.partner);
      check(subject&&subject.prior>0&&subject.prior<1&&frame.contacts.every(x=>x.report==null));
      check(Number.isFinite(frame.halfLife)&&frame.halfLife>0&&policy.publicQuality>=.5&&policy.publicQuality<=1&&policy.disguise>=0&&policy.disguise<=1);
      const s=prev?copy(prev):{owner:frame.owner,partner:frame.partner,third,book:[],next:0,
            logs:{inquiry:fresh(),offer:fresh(),covert:fresh()},l1:null};
      s.day=now;s.halfLife=frame.halfLife;s.quality=frame.network.accuracy;
      s.book=s.book.filter(x=>now-x.observed<ageLimit);
      const events=(batch.receipts||[]).map(e=>receipt(s,e));
      const packets=(batch.packets||[]).map(p=>add(s.book,p,s));
      const belief=infer(s,subject.prior,policy);
      const c=copy(policy);
      for(const kind of ["inquiry","offer","covert"]){
        const log=s.logs[kind],outer=c[kind];
        // Keep engine cooldowns and outstanding requests in addition to local history.
        const latest=(x,y)=>x===null?y:y===null?x:Math.max(x,y);
        outer.lastSame=latest(log.lastSame,outer.lastSame);
        outer.lastTarget=latest(log.lastTarget,outer.lastTarget);
        outer.pending=outer.pending!==false||log.pendingID!==null;
        if(log.rejections>0){
          outer.nativeUntil=Math.max(outer.nativeUntil,log.rejectedAt+360*2**(log.rejections-1));
        }
      }
      c.nextActionDay=Math.max(s.next,c.nextActionDay);
      const input={...frame,contacts:frame.contacts.map(x=>x===subject?{...x,prior:belief.p}:x)};
      const out=Info.compare(s.l1,input,c);
      if(!["ok","waiting","busy"].includes(out.status))return skip(out.status,prev||null);
      s.l1=out.state;
      return {...out,state:s,belief,packets,events,
        contactGate:Info.gate(now,c.inquiry,"inquiry",c.changed)};
    }catch(_){return skip("invalid",prev||null)}
  }
  return Object.freeze({step,forward});
})(typeof module!=="undefined"&&module.exports?require("./information.cjs"):Information);
if(typeof module!=="undefined"&&module.exports)module.exports=Signals;
