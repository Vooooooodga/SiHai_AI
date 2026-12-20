"use strict";
const Campaign=((L3,frame,defaults)=>{
  const issue=(edit={})=>({root:"r1",basis:"shipment1",source:"C",about:"B",topic:"supply",
    observed:30,issued:30,revision:0,path:["C","A"],claim:"good",channel:"public",
    lineage:true,visible:true,...edit});
  const echo=L3.forward(issue({path:["C","D"]}),"D","A");
  const ack=(result,token="q1")=>({kind:"inquiry",token,actor:"A",target:"C",result,confirmed:true});
  function replay(options={}){
    let state=null;const history=[];
    const rows=[
      [0,"先决定是否核实",[],[]],
      [1,"确认已向丙发出询问",[],[ack("sent")]],
      [30,"丙答复，认为乙能供货",[issue()],[ack("answered")]],
      [60,"丁转发丙的原话",options.echo===false?[]:[echo],[]],
      [90,"戊称发现供货风险",options.other===false?[]:[issue({root:"r2",source:"E",basis:options.linked?"shipment1":"port2",
          path:["E","A"],channel:"network",observed:90,issued:90,claim:"bad"})],[]],
      [120,"丙撤回最初说法",options.withdraw===false?[]:[issue({revision:1,issued:120,claim:"withdraw"})],[]],
      [150,"旧消息再次转来",options.echo===false?[]:[echo],[]],
      [361,"可重新评估同一问题",[],[]],
      [810,"没有新的独立证据",[],[]],
      [1530,"所有证据均过期",[],[]]
    ];
    for(const [d,title,packets,receipts] of rows){
      // The day-1 receipt is an external historical fact in all variants.
      const f=frame({day:d,independence:options.autonomy??0,envoy:options.envoy??"free"});
      const cfg=defaults({detect:options.detect??.25,norm:options.norm??2,authorised:options.authorised??true});
      const r=L3.step(state,f,cfg,{packets,receipts});
      if(!r.state||!r.belief)throw Error(r.status);
      state=r.state;
      history.push({day:d,title,packets:r.packets,events:r.events,status:r.status,choice:r.choice,p:r.belief.p,
        kept:r.belief.kept,merged:r.belief.correlated,gate:r.contactGate,
        stored:state.book.length,scores:r.rows?.map(x=>({id:x.id,net:x.net,reason:x.reason}))||[]})
    }
    return history
  }
  return Object.freeze({issue,echo,ack,replay});
})(...(typeof module!=="undefined"&&module.exports?[require("./signals.cjs"),require("./economy.cjs"),require("./settings.cjs")]:[Signals,economy,settings]));
if(typeof module!=="undefined"&&module.exports)module.exports=Campaign;
