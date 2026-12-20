// RMT-MIDI 0.2 independent native 6502 editor. No upstream RMT code copied.
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';

function build(){
 const base=0x4000, screen=0x8000, dl=0x8400, font=0x8800, mem=0x6000, ch=0x2fc, rtc=0x14;
 const b=[], labels={},fix=[];
 const L=n=>{if(n in labels)throw Error(n);labels[n]=base+b.length}, E=(...v)=>b.push(...v), I=(o,v)=>E(o,v&255);
 const A=(o,v,d=0)=>{E(o);if(typeof v==="string"){fix.push([b.length,v,d,"w"]);E(0,0)}else E((v+d)&255,(v+d)>>8)};
 const R=(o,n)=>{E(o);fix.push([b.length,n,0,"r"]);E(0)};
 const lda=(p,d=0)=>A(0xad,p,d), sta=(p,d=0)=>A(0x8d,p,d), set=(p,v,d=0)=>{I(0xa9,v);sta(p,d)}, jsr=p=>A(0x20,p), jmp=p=>A(0x4c,p), cmp=v=>I(0xc9,v);
 const long=(o,n)=>{E(o^0x20,3);jmp(n)};
 const sc=c=>c.charCodeAt(0)-32;
 const regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8];
 const initial=new Uint8Array(1024);
 const text=(row,col,s)=>{if(col+s.length>40)throw Error(s);[...s].forEach((c,i)=>initial[row*40+col+i]=sc(c))};
 text(0,0," PICO  /  RMT-MIDI                  0.2 ");
 text(1,0,"PAT:00 ROW:00 TR:1 OCT:4  OFFLINE");
 text(2,0,"ROW  N1 P V   N2 P V   N3 P V   N4 P V");
 text(20,0,"-/= ROW J/L TRACK O/P PAT Q/W OCTAVE");
 text(21,0,"Z S X D C V G B H N A M  NOTES");
 text(22,0,"F/T PROGRAM -/+   U/Y VELOCITY -/+");
 text(23,0,"SPACE REST  ESC EXIT  HEX VALUES");
 for(let i=0;i<40;i++){initial[i]|=128;initial[80+i]|=128;}
 for(let row=20;row<=23;row++){
   const line=Array.from(initial.slice(row*40,row*40+40),v=>String.fromCharCode(v+32)).join("");
   for(const match of line.matchAll(/(?:^| )([A-Z]|[-A-Z]\/[=A-Z]|SPACE|ESC)(?= )/g)){
     const start=row*40+match.index+match[0].length-match[1].length;
     for(let j=0;j<match[1].length;j++)initial[start+j]|=128;
   }
 }
 L("start");E(0xd8);
 regs.forEach((p,i)=>{lda(p);sta("saved",i)});
 set(0x22f,0);jsr("frame");
 for(const [p,v] of [[0x230,dl&255],[0x231,dl>>8],[0x2f3,2],[0x2f4,font>>8],[0x2c5,0x9e],[0x2c6,0x82],[0x2c8,0x82],[0x22f,0x22]])set(p,v);
 for(const [p,v] of [["pattern",0],["row",0],["track",0],["oct",4]])set(p,v);
 set(ch,255);jmp("redraw");
 L("loop");lda(ch);cmp(255);R(0xf0,"loop");E(0x48);set(ch,255);E(0x68);
 const cmds=[[28,"exit"],[14,"up"],[142,"up"],[15,"down"],[143,"down"],[1,"left"],[0,"right"],[8,"prev"],[10,"next"],[47,"octdown"],[46,"octup"],[56,"progdown"],[45,"progup"],[11,"veldown"],[43,"velup"],[33,"rest"]];
 // Atari CH raw scan codes, unmodified keys.
 for(const [k,n] of cmds){cmp(k);long(0xf0,n)}
 const notes=[[23,0],[62,1],[22,2],[58,3],[18,4],[16,5],[61,6],[21,7],[57,8],[35,9],[63,10],[37,11]];
 for(const [k,n] of notes){cmp(k);R(0xd0,"nk"+n);I(0xa9,n);jmp("note");L("nk"+n)}
 jmp("loop");
 function change(name,p,mask,inc){L(name);lda(p);E(0x18);I(0x69,inc);I(0x29,mask);sta(p);jmp("redraw")}
 change("up","row",63,255);change("down","row",63,1);change("left","track",3,255);change("right","track",3,1);change("prev","pattern",7,255);change("next","pattern",7,1);
 L("octdown");lda("oct");cmp(0);long(0xf0,"loop");A(0xce,"oct");jmp("redraw");
 L("octup");lda("oct");cmp(8);long(0xf0,"loop");A(0xee,"oct");jmp("redraw");
 function edit(name,offset,inc,min,max){L(name);jsr("select");lda("sel");E(0x18);I(0x69,offset);E(0xaa);jsr("readcell");cmp(inc===1?max:min);long(0xf0,"loop");E(0x18);I(0x69,inc===1?1:255);jsr("writecell");jmp("redraw")}
 edit("progdown",1,-1,0,127);edit("progup",1,1,0,127);edit("veldown",2,-1,1,127);edit("velup",2,1,1,127);
 L("rest");I(0xa9,255);jmp("putnote");
 L("note");sta("temp");lda("oct");E(0xa8);A(0xb9,"octaves");E(0x18);A(0x6d,"temp");
 L("putnote");E(0x48);jsr("select");lda("sel");E(0xaa,0x68);jsr("writecell");jmp("down");
 // Four 256-byte pages per pattern. Patch absolute indexed access, no zero page.
 L("select");lda("row");E(0x4a,0x4a,0x4a,0x4a);sta("page");
 lda("pattern");E(0x0a,0x0a,0x18);A(0x6d,"page");I(0x69,0x60);sta("readcell",2);sta("writecell",2);
 lda("row");I(0x29,15);E(0x0a,0x0a,0x0a,0x0a);sta("sel");lda("track");E(0x0a,0x0a,0x18);A(0x6d,"sel");sta("sel");E(0x60);
 L("readcell");A(0xbd,mem);E(0x60);
 L("writecell");A(0x9d,mem);E(0x60);
 L("redraw");jsr("select");set("inv",0);
 function pos(addr){set("out",addr&255,1);set("out",addr>>8,2)}
 pos(screen+40+4);lda("pattern");jsr("hex");pos(screen+40+11);lda("row");jsr("hex");pos(screen+40+17);lda("track");E(0x18);I(0x69,1);jsr("digit");pos(screen+40+23);lda("oct");jsr("digit");
 pos(screen+3*40);lda("page");E(0x0a,0x0a,0x0a,0x0a);sta("drawrow");I(0xa2,0);
 L("draw");lda("drawrow");jsr("hex");I(0xa9,0);jsr("emit");jsr("emit");
 L("cell");I(0xa9,0);sta("inv");A(0xec,"sel");R(0xd0,"normal");set("inv",128);L("normal");
 jsr("readcell");cmp(255);R(0xd0,"realnote");I(0xa9,sc("-"));jsr("emit");jsr("emit");jmp("after_note");L("realnote");jsr("hex");L("after_note");I(0xa9,0);jsr("emit");E(0xe8);jsr("readcell");jsr("hex");I(0xa9,0);jsr("emit");E(0xe8);jsr("readcell");jsr("hex");I(0xa9,0);jsr("emit");set("inv",0);E(0xe8,0xe8,0x8a);I(0x29,15);R(0xd0,"cell");A(0xee,"drawrow");I(0xe0,0);long(0xd0,"draw");jmp("loop");
 L("hex");E(0x48,0x4a,0x4a,0x4a,0x4a);jsr("digit");E(0x68);I(0x29,15);jsr("digit");E(0x60);
 L("digit");E(0xa8);A(0xb9,"digits");jmp("emit");
 L("emit");E(0x48);A(0x0d,"inv");L("out");A(0x8d,screen);A(0xee,"out",1);R(0xd0,"outdone");A(0xee,"out",2);L("outdone");E(0x68,0x60);
 L("exit");set(0x22f,0);jsr("frame");regs.slice(1).forEach((p,i)=>{lda("saved",i+1);sta(p)});lda("saved");sta(0x22f);set(ch,255);jsr("frame");E(0x60);
 L("frame");lda(rtc);L("wait");A(0xcd,rtc);R(0xf0,"wait");E(0x60);
 for(const n of ["pattern","row","track","oct","page","sel","temp","drawrow","inv"]){L(n);E(0)}
 L("saved");E(...Array(regs.length).fill(0));L("digits");E(...[..."0123456789ABCDEF"].map(sc));L("octaves");E(...Array.from({length:9},(_,i)=>12*(i+1)));
 for(const [p,n,d,t] of fix){let v=labels[n]+d;if(!Number.isInteger(v))throw Error(n);if(t==="r"){v-=base+p+1;if(v< -128||v>127)throw Error("branch "+n+" "+v);b[p]=v&255}else{b[p]=v&255;b[p+1]=v>>8}}
 if(base+b.length>mem)throw Error("code overlaps pattern");
 const patterns=new Uint8Array(8192);for(let i=0;i<patterns.length;i+=4){patterns[i]=255;patterns[i+2]=100}
 const display=[0x70,0x70,0x70,0x42,0,0x80,...Array(23).fill(2),0x41,0,0x84];
 const out=[255,255];function seg(addr,bytes){const end=addr+bytes.length-1;out.push(addr&255,addr>>8,end&255,end>>8,...bytes)}
 seg(base,b);seg(mem,patterns);seg(screen,initial);seg(dl,display);const glyphs=fs.readFileSync(new URL("../midimon/font.fnt",import.meta.url));if(glyphs.length!==1024)throw Error("shared font size");seg(font,glyphs);seg(0x2e0,[0,0x40]);
 return {data:Uint8Array.from(out),labels};
}

function selfTest(){
 const {data,labels:l}=build(),m=new Uint8Array(65536);let p=2;
 while(p<data.length){let a=data[p]|data[p+1]<<8,e=data[p+2]|data[p+3]<<8;p+=4;m.set(data.slice(p,p+e-a+1),a);p+=e-a+1}
 let pc=0x4000,a=0,x=0,y=0,z=false,c=false,done=false;const stack=[];
 const regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8];regs.forEach((r,i)=>m[r]=i+1);
 const f=v=>{v&=255;z=v===0;return v}, byte=()=>m[pc++],word=()=>byte()|byte()<<8,rd=k=>k===0x14?++m[k]&255:m[k],compare=(v,w)=>{c=v>=w;f(v-w)},adc=v=>{const s=a+v+Number(c);c=s>255;a=f(s)};
 function step(){const op=byte();switch(op){
 case 0xd8:break;case 0xa9:a=f(byte());break;case 0xa2:x=f(byte());break;case 0xad:a=f(rd(word()));break;case 0xbd:a=f(rd(word()+x));break;case 0xb9:a=f(rd(word()+y));break;case 0x8d:m[word()]=a;break;case 0x9d:m[word()+x]=a;break;case 0x20:{let v=word();stack.push(pc);pc=v;break}case 0x4c:pc=word();break;case 0x60:if(stack.length)pc=stack.pop();else done=true;break;case 0x48:stack.push(a);break;case 0x68:a=f(stack.pop());break;
 case 0xc9:compare(a,byte());break;case 0xe0:compare(x,byte());break;case 0xcd:compare(a,rd(word()));break;case 0xec:compare(x,rd(word()));break;
 case 0xf0:case 0xd0:case 0xb0:case 0x90:{let d=byte();if(d>127)d-=256;if(op===0xf0?z:op===0xd0?!z:op===0xb0?c:!c)pc+=d;break}
 case 0x18:c=false;break;case 0x69:adc(byte());break;case 0x6d:adc(rd(word()));break;case 0x29:a=f(a&byte());break;case 0x0d:a=f(a|rd(word()));break;case 0x0a:c=!!(a&128);a=f(a<<1);break;case 0x4a:c=!!(a&1);a=f(a>>1);break;case 0xaa:x=f(a);break;case 0xa8:y=f(a);break;case 0x8a:a=f(x);break;case 0xe8:x=f(x+1);break;case 0xee:{let k=word();m[k]=f(m[k]+1);break}case 0xce:{let k=word();m[k]=f(m[k]-1);break}default:throw Error("opcode "+op.toString(16)+" @ "+(pc-1).toString(16));}}
 function run(){for(let i=0;i<100000;i++){if(done||pc===l.loop)return;step()}throw Error("timeout")}
 function key(k){m[0x2fc]=k;step();run()}
 function assert(v,s){if(!v)throw Error(s)}
 const line=r=>Array.from(m.slice(0x8000+r*40,0x8000+(r+1)*40),v=>String.fromCharCode((v&127)+32)).join("");
 run();assert(line(3).startsWith("00  -- 00 64"),line(3));assert(m[0x807c]&128,"cursor");
 key(14);assert(m[l.row]===63,"up wrap");key(143);assert(m[l.row]===0,"down wrap");
 assert(line(0).includes("RMT-MIDI")&&line(1).includes("ROW:00"),"header");
 key(23);assert(m[0x6000]===60&&m[l.row]===1,"C4");
 key(1);assert(m[l.track]===3,"track wrap");key(37);assert(m[0x601c]===71&&m[l.row]===2,"B4");
 key(142);key(45);key(43);assert(m[0x601d]===1&&m[0x601e]===101,"edit");
 key(10);assert(m[l.pattern]===1&&m[0x641c]===255,"pattern isolation");key(23);assert(m[0x641c]===60,"second pattern");
 key(8);key(142);assert(m[0x601c]===71,"original pattern");key(33);assert(m[0x601c]===255,"rest");
 for(let i=0;i<14;i++)key(15);assert(m[l.row]===16&&line(3).startsWith("10"),"page scroll");
 key(23);assert(m[0x610c]===60,"page note");
 key(28);assert(done&&regs.every((r,i)=>m[r]===i+1),"restore");
 return "PASS XEX segments, 6502 mocked execution, note entry, track wrap, program/velocity, pattern isolation, rest, scrolling, display restore";
}

export {build,selfTest};
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
 const args=process.argv.slice(2);
 if(args.length===1 && args[0]==='--self-test')console.log(selfTest());
 else if(args.length<=1){const name=args[0]||'RMTMIDI.XEX'; const {data}=build(); console.log(selfTest()); fs.writeFileSync(name,data); console.log(name+' '+data.length+' bytes');}
 else {console.error('Usage: node build-rmt-midi.mjs [--self-test | OUTPUT.XEX]');process.exitCode=1;}
}
