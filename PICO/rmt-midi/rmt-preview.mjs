// Independent RMT-format MIDI preview; no upstream source copied.
// Based on documented RMT 1.x file format and observed legacy driver behaviour.
// Original RMT by Radek Sterba (Raster); upstream 166605b7ecd588a3aa1ead3aff6271b45c2beb2a.
import fs from "node:fs";
import { pathToFileURL } from "node:url";

function parseRmt(bytes) {
  const a=Uint8Array.from(bytes), w=(p)=>a[p]|a[p+1]<<8;
  const fail=(m)=>{throw Error(m)};
  if(a.length<22||w(0)!==65535)fail("Not an RMT binary load file");
  const base=w(2),end=w(4),size=end-base+1;
  if(size<16||size+6>a.length)fail("Truncated module segment");
  const m=a.slice(6,6+size), word=p=>m[p]|m[p+1]<<8;
  const signature=String.fromCharCode(...m.slice(0,4));
  if(!["RMT4","RMT8"].includes(signature)||m[7]!==1)fail("Only RMT4/RMT8 format 1 supported");
  const voices=Number(signature[3]), rows=m[4]||256, speed=m[5]||256;
  const offsets=[8,10,12,14].map(p=>word(p)-base);
  const [inst,lo,hi,seq]=offsets, count=hi-lo;
  if(!(16<=inst&&inst<=lo&&lo<=hi&&hi+count<=seq&&seq<size&&count<=254&&(lo-inst)%2===0&&(lo-inst)/2<=64))fail("Invalid table layout");
  const ptrs=Array.from({length:count},(_,i)=>(m[lo+i]|m[hi+i]<<8));
  const trackOffsets=ptrs.filter(Boolean).map(p=>p-base);
  if(trackOffsets.some(p=>p<hi+count||p>=seq))fail("Invalid track pointer");
  const instOffsets=Array.from({length:(lo-inst)/2},(_,i)=>word(inst+2*i)).filter(Boolean).map(p=>p-base);
  if(instOffsets.some(p=>p<hi+count||p>=seq))fail("Invalid instrument pointer");
  const boundaries=[...new Set([...trackOffsets,...instOffsets,seq])].sort((a,b)=>a-b);
  const tracks=ptrs.map(p=>p?m.slice(p-base,Math.min(p-base+256,boundaries.find(b=>b>p-base))):null);
  const order=[];
  for(let p=seq;p<size;){
    if(m[p]===254){
      if(p+4>size)fail("Truncated song jump");
      const target=word(p+2)-base-seq;
      if(target<0||target%voices!==0||target+seq>=size)fail("Invalid song jump");
      order.push({jump:target/voices});
      // Stereo jump can be the final four bytes, not a full 8-byte row.
      p+=Math.min(voices,size-p);
    }else{
      if(p+voices>size)fail("Truncated song line");
      const ids=Array.from(m.slice(p,p+voices));
      if(ids.some(i=>i!==255&&(i>=tracks.length||!tracks[i])))fail("Missing track in song line");
      order.push({tracks:ids});p+=voices;
    }
  }
  return {signature,voices,rows,speed,tracks,order};
}

function stepTrack(state, track) {
  if(!track)return {kind:"hold"};
  if(state.wait>0){state.wait--;return {kind:"hold"}}
  let speed;
  const next=()=>{if(state.pos>=track.length)throw Error("Track data exhausted");return track[state.pos++]};
  for(let n=0;n<256;n++){
    const b=next(),note=b&63,high=b>>6;
    if(note<=61){
      const d=next(),volume=((d&3)<<2)|high;
      return {kind:note===61?"volume":"note",note,instrument:d>>2,volume,speed};
    }
    if(note===62){state.wait=(high||next()||256)-1;return {kind:"hold",speed}}
    if(b===255)return {kind:"end",speed};
    if(b&128){state.pos=next();continue}
    speed=next()||256;
  }
  throw Error("Track command loop without a timed row");
}

function renderRmt(module,{hz=50,programs={},maxRows=16384}={}) {
  if(![50,60].includes(hz))throw Error("Frame rate must be 50 or 60");
  if(!Number.isInteger(maxRows)||maxRows<1||maxRows>100000)throw Error("Invalid row limit");
  for(const [k,v] of Object.entries(programs))if(!/^(0|[1-9][0-9]?)$/.test(k)||Number(k)>63||!Number.isInteger(v)||v<0||v>127)throw Error("Invalid instrument map");
  const events=[], active=Array(module.voices).fill(null),patch=Array(module.voices).fill(-1);
  let frames=0,rows=0,speed=module.speed,line=0,termination="end of sequence";
  const seen=new Set();
  const emit=(...data)=>events.push({tick:Math.round(frames*1000/hz),data});
  const stop=c=>{if(active[c]!==null){emit(128|c,active[c],0);active[c]=null}};
  const velocity=v=>Math.round(v*127/15);
  while(line<module.order.length){
    if(seen.has(line)){termination="first song loop";break}
    seen.add(line);
    const entry=module.order[line];
    if("jump" in entry){line=entry.jump;continue}
    const states=entry.tracks.map(()=>({pos:0,wait:0}));
    for(let row=0;row<module.rows;row++){
      const actions=[];
      for(let c=0;c<module.voices;c++){
        const x=stepTrack(states[c],entry.tracks[c]===255?null:module.tracks[entry.tracks[c]]);
        if(x.speed!==undefined)speed=x.speed;
        actions.push(x);
        if(x.kind==="end")break;
      }
      // RMT's early END advances to the next order line at the same instant.
      // For this approximation, discard partial row actions.
      if(actions.some(x=>x.kind==="end"))break;
      if(++rows>maxRows)throw Error("Row limit exceeded");
      for(let c=0;c<actions.length;c++){
        const x=actions[c];
        if(x.kind==="note"){
          stop(c);
          if(!x.volume)continue;
          const p=programs[x.instrument]??x.instrument;
          if(patch[c]!==p){emit(192|c,p);patch[c]=p}
          emit(176|c,11,127); // Reset previous volume-only expression.
          active[c]=x.note+36;
          emit(144|c,active[c],velocity(x.volume));
        }else if(x.kind==="volume"){
          if(!x.volume)stop(c);
          else if(active[c]!==null)emit(176|c,11,velocity(x.volume));
        }
      }
      frames+=speed;
      if(frames/hz>600)throw Error("Preview exceeds ten minutes");
      if(events.length>200000)throw Error("Event limit exceeded");
    }
    line++;
  }
  for(let c=0;c<module.voices;c++)stop(c);
  return {events,endTick:Math.round(frames*1000/hz),rows,termination};
}

function smf(result) {
  const vlq=n=>{if(!Number.isInteger(n)||n<0||n>0xfffffff)throw Error("Invalid MIDI delta");const b=[n&127];while((n=Math.floor(n/128)))b.unshift((n&127)|128);return b};
  const be=(n,k)=>Array.from({length:k},(_,i)=>Math.floor(n/256**(k-1-i))&255);
  const chunk=[0,255,81,3,15,66,64]; // 1,000,000 us/qn; 1000 PPQN = 1ms
  let last=0;
  for(const e of result.events){chunk.push(...vlq(e.tick-last),...e.data);last=e.tick}
  chunk.push(...vlq(result.endTick-last),255,47,0);
  const out=[77,84,104,100,0,0,0,6,0,0,0,1,3,232,77,84,114,107,...be(chunk.length,4)];
  return Uint8Array.from(out.concat(chunk));
}

function selfTest() {
  const assert=(b,m)=>{if(!b)throw Error(m)};
  // Synthetic module: C at full volume, two-row hold, volume zero, end.
  const body=[82,77,84,52,8,4,1,1,16,64,16,64,17,64,26,64,18,64,192,3,190,61,0,255,0,0,0,255,255,255,254,0,26,64];
  const bytes=[255,255,0,64,(body.length-1)&255,64,...body];
  const mod=parseRmt(bytes),r=renderRmt(mod),mid=smf(r);
  assert(r.rows===4&&r.endTick===320,"timing/loop");
  assert(r.events.some(e=>e.tick===0&&e.data.join(",")==="144,36,127"),"note/volume");
  assert(r.events.some(e=>e.tick===240&&e.data.join(",")==="128,36,0"),"note off");
  assert(String.fromCharCode(...mid.slice(0,4))==="MThd","SMF");
  assert(stepTrack({pos:0,wait:0},[63,7,0,0]).speed===7,"speed");
  assert(stepTrack({pos:0,wait:0},[191,2,62,4]).kind==="hold","jump");
  for(const bad of [bytes.slice(0,10),[...bytes.slice(0,13),2,...bytes.slice(14)]]){
    let rejected=false;try{parseRmt(bad)}catch{rejected=true}assert(rejected,"malformed accepted");
  }
  let rejected=false;try{stepTrack({pos:0,wait:0},[191,0])}catch{rejected=true}assert(rejected,"infinite command loop");
  return "PASS synthetic RMT parser, note/volume, pause, tempo, track jump, loop termination, malformed input, SMF header";
}

export {parseRmt,stepTrack,renderRmt,smf,selfTest};
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  try {
    const args=process.argv.slice(2);
    if(args.length===1&&args[0]==="--self-test"){console.log(selfTest());}
    else {
      if(args.length<2||args.length>4)throw Error("Usage: node rmt-preview.mjs INPUT.RMT OUTPUT.MID [50|60] [map.json]");
      const [input,output,rate,map]=args;
      if(!/\.mid$/i.test(output))throw Error("Output must have .MID extension");
      const m=parseRmt(fs.readFileSync(input));
      const programs=map?JSON.parse(fs.readFileSync(map,"utf8")):{};
      const r=renderRmt(m,{hz:rate?Number(rate):50,programs});
      const data=smf(r);
      fs.writeFileSync(output,data,{flag:"wx"});
      console.log(m.signature+"; "+r.rows+" rows; "+r.events.length+" events; "+r.endTick+" ms; "+data.length+" bytes; "+r.termination);
      console.log("Approximate GM preview only: no POKEY envelopes, effects, or tuning.");
    }
  }catch(e){console.error(e.message);process.exitCode=1}
}
