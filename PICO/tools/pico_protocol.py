"""PICO Bus application ABI 1. Stable IDs also select Atari BASIC calls."""
from pathlib import Path
import argparse
import json
from asm6502 import ASM
import pico_bus as bus
import pico_timesync

ROOT=Path(__file__).resolve().parents[1]
# id, public name, wire, AUX1, AUX2. A/X are caller bytes. Tags use X bit 0.
OPS={}
def add(i,name,wire,lo=0,hi=0):
    if i in OPS or any(row[0]==name for row in OPS.values()):raise ValueError(name)
    OPS[i]=(name,wire,lo,hi)

for i,name in [(1,'identify'),(2,'rt_discover'),(3,'usb_status'),
               (30,'midi_input'),(31,'midi_poll'),(32,'midi_release'),
               (33,'midi_piano'),(34,'midi_axiom'),(35,'midi_directory'),
               (36,'midi_select'),(37,'midi_play'),(38,'midi_stop'),
               (39,'midi_status'),(40,'midi_peaks'),(41,'midi_play_no_drums'),
               (42,'seq_status'),(43,'seq_stop'),(44,'seq_play'),
               (45,'seq_loop'),(46,'seq_record'),(47,'gaia_poll'),
               (48,'gaia_identify'),(49,'gaia_capture'),(50,'profile_current'),
               (51,'gaia_version'),(52,'profile_select')]:
    w,l,h=bus.CALLS[name]
    add(i,name,w,'A' if l is None else l,'X' if h is None else h)
add(4,'rt_player','realtime',1)
for i,name in enumerate(('sd_status','sd_open_read','sd_read','sd_create','sd_write',
                         'sd_abort','sd_commit','sd_list'),10):
    block=i in (12,14,17)
    add(i,name,'sd_finish' if i in (15,16) else name,'A' if block else int(i==16),'X' if block else 0)
add(53,'channel_info','metadata','A')
for i,(name,arg) in enumerate([('net_poll',0),('net_join',1),('net_close',2),
        ('time_sync',3),('telnet',4),('net_status',5),('net_time',6),
        ('ftp',8),('ftp_download',9),('ping',10),('telnet80',11),
        ('vga_telnet25',21),(None,22),('vga_telnet30',23),
        (None,24),('vga_test',25),('vga_alt',26)],60):
    if name:add(i,name,'wifi',arg,'tag')
add(77,'terminal_key','wifi','A','key')
add(80,'vga_music','metadata',88,250)
add(81,'vga_multi','metadata',91,250)
add(82,'vga_close','metadata',0,251)
add(83,'vga_select','metadata','A',252)
add(84,'vga_meters','vu16',27)
add(85,'vga_route','metadata','A',249)
add(86,'ansi_telnet','wifi',28,'tag')
# Retired IDs 72, 74, 87 and WF1 launch arguments 22, 24, 29 stay reserved.
add(88,'vga_palette','wifi',30,'tag')
add(90,'fw_check','fw_check')
add(91,'fw_status','fw_status')
add(92,'vga_gaia',*bus.CALLS['vga_gaia'])
add(93,'vga_saa',*bus.CALLS['vga_saa'])
add(94,'saa_select','metadata','A',248)
add(95,'saa_play',*bus.CALLS['saa_play'])
# GFX1: control reads, followed by fully specified absolute draw writes.
for i,name in enumerate(('vga_gfx_probe','vga_gfx_open','vga_gfx_close'),100):
    add(i,name,'gfx_control',i-100)
for i,name in enumerate(('vga_clear','vga_point','vga_line','vga_box','vga_fillbox',
                         'vga_circle','vga_fillcircle','vga_tile_row'),103):
    add(i,name,'gfx_draw',i-103)
add(111,'vga_text','gfx_draw',8)
for i,name in enumerate(('music_probe','music_open','music_play','music_stop','music_close'),120):
    add(i,name,'mus_control',i-120,'X' if name=='music_play' else 0)
add(125,'music_load','mus_load','A')
add(130,'network_terminal','wifi',32,'tag')
OPS=dict(sorted(OPS.items()))

# Only the interactive RAM-resident updater emits these guarded commands.
def bind_updater(a,dst,capacity):
    bind(a,dst,capacity,'fw_check')
    bus.emit(a,'api_fw_write','fw_write',dst,low=0x5a,high=0xa5)
    bind(a,dst,capacity,'fw_status')
    bus.emit(a,'api_fw_restart','fw_restart',dst,low=0x5a,high=0xa5)
    bind(a,dst,capacity,'identify')


TIMESYNC = dict(id=78, name='timesync', kind='composite', steps=[66,63,60,62],
                length=48, result=['day','month','year_2000','hour','minute','second','error'])

def rgb111(index):
    """GFX1 compatibility byte for RGB111 pins in R,G,B order."""
    if index not in range(8):raise ValueError('RGB111 index')
    return (7 if index&1 else 0)|(56 if index&2 else 0)|(192 if index&4 else 0)

def rgb332(red,green,blue):
    """Pack 8-bit components for GFX1, least significant red first."""
    if not all(isinstance(n,int) and 0<=n<=255 for n in (red,green,blue)):
        raise ValueError('expected RGB bytes')
    return (red*7+127)//255 | ((green*7+127)//255)<<3 | ((blue*3+127)//255)<<6

def clock_code(base,dst):
    if not 0x400<=dst<=0x10000-48:raise ValueError('invalid clock buffer')
    commands={OPS[i][0]:OPS[i][2] for i in TIMESYNC['steps']}
    return pico_timesync.routine(base,dst,commands)

def basic_clock(base):
    # The generated BASIC loader aligns the code and relocates high bytes.
    # USR with no arguments pops the zero count and returns A via FR0.
    stub=bytes([0x68,0x20,11,base>>8,0x85,212,0xa9,0,0x85,213,0x60])
    code=stub+clock_code(base+len(stub),base+1024)
    assert len(code)<=1024 and not base%256
    return code

def registry():
    rows=[]
    for i,(name,w,l,h) in OPS.items():
        wire=bus.WIRES[w]
        rows.append(dict(id=i,name=name,command=wire.command,aux1=l,aux2=h,
                         direction=wire.direction,length=wire.length,
                         timeout=wire.timeout,magic=wire.magic.hex()))
    return sorted(rows+[TIMESYNC],key=lambda row:row["id"])

def bind(a,dst,capacity,*names):
    """Emit selected JSR targets. A=low or data, X=high or WF1 parity."""
    by_name={n:(w,l,h) for n,w,l,h in OPS.values()}
    for name in names:
        if name=='timesync':
            if capacity<48:raise ValueError('short timesync buffer')
            if 'api_timesync' in a.labels:raise ValueError('duplicate timesync')
            a.label('api_timesync')
            code=clock_code(a.base+len(a.b),dst)
            if a.base+len(a.b)+len(code)>65536:raise ValueError("clock code overflow")
            if a.base<dst+48 and dst<a.base+len(a.b)+len(code):
                raise ValueError('clock buffer overlaps code')
            a.e(*code)
            continue
        w,l,h=by_name[name]
        if capacity<bus.WIRES[w].length:raise ValueError('short buffer: '+name)
        label='api_'+name
        if h in ('tag','key'):
            a.label(label)
            a.e(0x48,0x8a,0x29,1,0x09,90 if h=='key' else 88,0xaa,0x68)
            label+='_wire'
            h='X'
        bus.emit(a,label,w,dst,None if l=='A' else l,None if h=='X' else h)

def usr():
    # USR(ADR(C$),ADR(B$),command,direction,length,timeout,aux16)
    # Position-independent. No page 6 or private zero-page allocation.
    a=ASM(0);E=a.e;I=a.i;A=a.a
    # CLD selects binary arithmetic. PLA takes the argument count off
    # the hardware stack. A bad count still leaves two bytes per argument
    # to discard before RTS can find BASIC's saved return address.
    E(0xd8,0x68);I(0xc9,6);a.r(0xf0,'ok')
    E(0xaa);a.r(0xf0,'invalid')
    a.label('drop');E(0x68,0x68,0xca);a.r(0xd0,'drop')
    a.label('invalid');I(0xa9,0);a.r(0xf0,'result')
    a.label('ok')
    # The OS device control block starts at $0300. Select Pico $6D,
    # unit 1 and clear the spare byte and length high byte.
    for offset,value in [(0,109),(1,1),(7,0),(9,0)]:
        I(0xa9,value);A(0x8d,0x300+offset)
    # BASIC presents each word high byte first. Store both halves of
    # the buffer address and AUX word. Consume the unused high byte
    # of each one-byte argument so that the next PLA stays aligned.
    for high,low in [(5,4),(None,2),(None,3),(None,8),(None,6),(11,10)]:
        E(0x68)
        if high is not None:A(0x8d,0x300+high)
        E(0x68);A(0x8d,0x300+low)
    # JSR SIOV. Read DSTATS after the call, then return that byte as
    # a positive BASIC integer in $D4/$D5. A bad argument count returns 0.
    A(0x20,0xe459);E(0xd8);A(0xad,0x303)
    a.label('result');E(0x85,0xd4,0xa9,0,0x85,0xd5,0x60)
    return a.finish()

# These numbered remarks are part of the Atari listing. Mandelbrot takes
# the same library from 7950 onward and adds its own application notes.
BASIC_REMARKS = '''12 REM ASK THE PICO FOR ITS VERSION AND LIVE STATUS.
14 REM THE EXAMPLE ENDS AT 90. THE REST IS A TOOLKIT.
16 REM FIRST SET UP THE BUFFER AND MACHINE CODE ONCE.
22 REM OP IS A PUBLIC CALL NUMBER. 1 MEANS IDENTIFY.
32 REM ONLY USE THE REPLY IF ST IS 1.
42 REM B POINTS TO BYTE ZERO. THE FIRST FOUR BYTES IDENTIFY THE REPLY.
44 REM SHOW MAJOR, MINOR AND PATCH IN DECIMAL.
52 REM OP 2 ASKS WHICH REAL TIME FEATURES ARE AVAILABLE.
54 REM THIS CALL REUSES B AND REPLACES THE PREVIOUS REPLY.
72 REM CAPS AND FLAGS ARE SETS OF BITS. SEE THE RT1 GUIDE.
82 REM TO TRY ANOTHER READ INSERT IT BEFORE LINE 90.
84 REM END KEEPS EXECUTION OUT OF THE LIBRARY BELOW.
7950 REM LIBRARY - COPY FROM HERE TO THE END FOR ANOTHER PROGRAM.
7960 REM CALL 8000 ONCE. THEN SET OP AND CALL 8500 AS NEEDED.
7970 REM C$ HOLDS 6502 CODE. B$ HOLDS REQUESTS AND REPLIES.
7980 REM D$ IS A TABLE OF INSTRUCTIONS FOR EACH BUS OPERATION.
8005 REM READ THE USR ROUTINE FROM DATA AND STORE ONE BYTE AT A TIME.
8025 REM RESERVE 130 BYTES. SET B TO THEIR ADDRESS AND CLEAR THEM.
8031 REM EACH OP HAS 14 BYTES AT DP+14*OP. ZERO MEANS UNUSED.
8035 REM LOAD ONE RECORD PER ID. ID ZERO ENDS THE TABLE.
8037 REM READ 7 FIXED FIELDS THEN ML EXPECTED REPLY BYTES.
8044 REM THE FULL SDK ALSO LOADS A CLOCK ROUTINE FOR OP 78.
8046 REM TC IS A PAGE BOUNDARY. 8052 ADJUSTS INTERNAL ADDRESSES.
8053 REM AL AND AH ARE OPTIONAL ARGUMENTS. TG IS A NETWORK TAG.
8400 REM BUS DISPATCH - ST STARTS AT ZERO TO FLAG INVALID INPUT.
8511 REM FIND THE COMMAND FOR OP. RETURN IF ITS SLOT IS EMPTY.
8513 REM DR IS DIRECTION. NB IS BYTE COUNT. TM IS TIMEOUT.
8515 REM LO AND HI ARE AUXILIARY BYTES. ML IS THE SIGNATURE LENGTH.
8520 REM REPLACE PLACEHOLDERS ONLY FOR CALLS THAT NEED ARGUMENTS.
8548 REM USR CALLS THE 6502 CODE IN C$ WITH SIX NUMBERS.
8549 REM IT FILLS THE ATARI DEVICE CONTROL BLOCK AND CALLS SIO.
8553 REM THE OS RETURNS STATUS IN ST. ONLY 1 MEANS SUCCESS.
8558 REM COMPARE THE REPLY PREFIX WITH THE TABLE AT P+7.
8559 REM FOR GRAPHICS CONTROL THIS IS GFX1 AND VERSION 1.
8600 REM CLOCK ONLY - OP 78 RUNS THE OPTIONAL TIME ROUTINE.
8900 REM MACHINE CODE FOR USR. KEEP THESE BYTES IN ORDER.
8910 REM THE ANNOTATED LISTING SHOWS HOW THE STACK IS READ.
8920 REM THE FIRST 216 IS CLD. 104 IS PLA. THE LAST 96 IS RTS.
9900 REM RECORDS - ID,COMMAND,DIRECTION,LENGTH,TIMEOUT,LO,HI,ML.
9910 REM ML BYTES FOLLOW WHEN A REPLY SIGNATURE IS EXPECTED.
10995 REM CONTROL - COMMAND 116 READS 12 BYTES FOR PROBE,OPEN,CLOSE.
11095 REM TILE ROW - COMMAND 117 WITH AUX 7 WRITES 84 BYTES.
19980 REM ZERO ID ENDS THE RECORDS. CLOCK MACHINE CODE FOLLOWS.'''


def basic():
    code=usr()
    clock=basic_clock(0x1000)
    # Assemble one page apart. Only high bytes of internal addresses
    # change. Line 8052 adds the actual page difference at those offsets.
    reloc=[i for i,(a,b) in enumerate(zip(clock,basic_clock(0x1100))) if a!=b]
    lines=['10 REM PICO BUS 1 - READ ONLY DEMO',
        '20 GOSUB 8000','30 OP=1:GOSUB 8500','40 IF ST<>1 THEN PRINT "SIO ";ST:END',
        '50 PRINT "FW ";PEEK(B+4);".";PEEK(B+5);".";PEEK(B+7)',
        '60 OP=2:GOSUB 8500','70 IF ST<>1 THEN PRINT "RT1 UNAVAILABLE":END',
        '80 PRINT "CAPS ";PEEK(B+36);" FLAGS ";PEEK(B+37)','90 END',
        '8000 DIM C$('+str(len(code))+'),B$(130),D$('+str(14*(max(OPS)+1))+')',
        '8010 RESTORE 9000:FOR J=1 TO '+str(len(code)),
        '8020 READ V:C$(J)=CHR$(V):NEXT J',
        '8030 B$(130)=CHR$(0):B=ADR(B$):FOR J=0 TO 129:POKE B+J,0:NEXT J',
        '8032 D$('+str(14*(max(OPS)+1))+')=CHR$(0):DP=ADR(D$)',
        '8033 FOR J=0 TO '+str(max(OPS))+':POKE DP+14*J,0:NEXT J',
        '8034 RESTORE 10000','8036 READ ID:IF ID=0 THEN GOTO 8048',
        '8038 P=DP+14*ID:FOR J=0 TO 6:READ V:POKE P+J,V:NEXT J',
        '8040 ML=PEEK(P+6):IF ML=0 THEN GOTO 8036',
        '8042 FOR J=1 TO ML:READ V:POKE P+6+J,V:NEXT J:GOTO 8036',
        '8048 DIM TS$(1327):TS$(1327)=CHR$(0):TC=256*INT((ADR(TS$)+255)/256)',
        '8050 RESTORE 20000:FOR J=0 TO '+str(len(clock)-1)+':READ V:POKE TC+J,V:NEXT J',
        '8052 FOR J=1 TO '+str(len(reloc))+':READ V:POKE TC+V,PEEK(TC+V)+TC/256-16:NEXT J',
        '8054 AL=0:AH=0:TG=0:RETURN',
        '8500 ST=0:IF AL<0 OR AL>255 OR AH<0 OR AH>255 THEN RETURN',
        '8502 IF INT(AL)<>AL OR INT(AH)<>AH THEN RETURN',
        '8503 IF OP=78 THEN GOTO 8700',
        '8504 IF OP=36 AND AL=0 THEN RETURN',
        '8506 IF (OP=35 OR OP=36) AND AL>64 THEN RETURN',
        '8510 IF OP<1 OR OP>'+str(max(OPS))+' OR INT(OP)<>OP THEN RETURN',
        '8512 P=DP+14*OP:CM=PEEK(P):IF CM=0 THEN RETURN',
        '8514 DR=PEEK(P+1):NB=PEEK(P+2):TM=PEEK(P+3)',
        '8516 LO=PEEK(P+4):HI=PEEK(P+5):ML=PEEK(P+6)',
        '8540 IF LO=255 THEN LO=AL','8542 IF HI=255 AND CM<>113 THEN HI=AH',
        '8544 IF HI=254 AND CM=113 THEN HI=88+TG',
        '8546 IF HI=253 AND CM=113 THEN HI=90+TG',
        '8550 ST=USR(ADR(C$),B,CM,DR,NB,TM,LO+256*HI)',
        '8552 IF CM=113 THEN TG=1-TG','8554 IF ST<>1 THEN RETURN','8556 IF ML=0 THEN GOTO 8582',
        '8560 FOR J=0 TO ML-1:IF PEEK(B+J)<>PEEK(P+7+J) THEN ST=0',
        '8570 NEXT J:IF ST<>1 THEN RETURN',
        '8580 IF CM=115 AND PEEK(B+38)<>LO THEN ST=0',
        '8582 IF CM=98 AND (PEEK(B)>128 OR PEEK(B+1)<>0) THEN ST=0',
        '8584 IF CM=82 AND (PEEK(B+6)>6 OR PEEK(B+7)>128) THEN ST=0',
        '8586 IF CM=115 AND PEEK(B+34)>20 THEN ST=0',
        '8588 IF CM=103 AND PEEK(B)>2 THEN ST=0',
        '8590 RETURN',
        '8700 ST=USR(TC):TG=0',
        '8710 FOR J=0 TO 6:POKE B+J,PEEK(TC+1024+J):NEXT J:RETURN']
    def data(no,values):lines.append(str(no)+' DATA '+','.join(map(str,values)))
    for i in range(0,len(code),12):data(9000+i,code[i:i+12])
    for r in registry():
        if r.get('kind')=='composite':continue
        sig=bytes.fromhex(r['magic'])
        if len(sig)>7 or r['aux1']==255 or r['aux2']==255 or (r['command']==113 and r['aux2'] in (253,254)):
            raise ValueError('BASIC descriptor overflow')
        data(10000+10*r['id'],[r['id'],r['command'],r['direction'],r['length'],r['timeout'],
            255 if r['aux1']=='A' else r['aux1'],{'X':255,'tag':254,'key':253}.get(r['aux2'],r['aux2']),len(sig),*sig])
    data(19990,[0]*8)
    for i in range(0,len(clock),12):data(20000+i,clock[i:i+12])
    for i in range(0,len(reloc),12):data(22000+i,reloc[i:i+12])
    lines.extend(BASIC_REMARKS.splitlines())
    lines.sort(key=lambda line: int(line.split()[0]))
    # ENTER would silently replace a line with a duplicate number.
    assert len({int(line.split()[0]) for line in lines}) == len(lines)
    assert all(len(line)<110 for line in lines)
    return '\n'.join(lines)+'\n'

def reference():
    lines=['# PICO Bus 1 operation catalogue','','Generated by `PICO/tools/pico_protocol.py`. See the [programming guide](protocol.md) for usage, ownership and payload layouts.','','| ID | Name | CMD | AUX1 | AUX2 | SIO | Bytes | Timeout | Prefix (hex) |','|---:|---|---|---|---|---|---:|---:|---|']
    for r in registry():
        if r.get('kind')=='composite':
            lines.append('| 78 | [`timesync`](protocol.md#timesynccom) | WF1 | 66 → 63 → 60 loop → 62 | automatic | composite | 48 | 180 polls | verified BW-DOS time |')
            continue
        lines.append('| {id} | `{name}` | `${command:02X}` | {aux1} | {aux2} | {rw} | {length} | {timeout} | {sig} |'.format(**r,rw='read' if r['direction']==64 else 'write',sig=r['magic'] or '—'))
    lines.extend(['','[PICOUPD.COM maintenance workflow and protected commands](protocol.md#picoupdcom)'])
    return '\n'.join(lines)+'\n'

def generate(check=False,out=None):
    listing=basic()
    files={'docs/protocol-calls.md':reference().encode(),
           'sdk/bus-v1.json':(json.dumps(registry(),indent=2)+'\n').encode(),
           'sdk/PICOBUS.LST':listing.replace('\n','\x9b').encode('latin1'),
           'sdk/picobus.bas.txt':listing.encode()}
    if out is not None:
        import build_timesync, build_picoupd
        files['sdk/TIMESYNC.COM']=build_timesync.build()
        files['sdk/PICOUPD.COM']=build_picoupd.build()[0]
        base='https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/blob/main/PICO/'
        for doc in ('protocol.md','pico-bus.md','realtime-bus.md','vga-gfx.md','media-sdk.md'):
            text=(ROOT/'docs'/doc).read_text(encoding='utf-8')
            text=text.replace('](../sdk/','](').replace('](../',']('+base)
            for name in ('wifi.md','pcsync-update.md'):
                text=text.replace(']('+name+')',']('+base+'docs/'+name+')')
            files['docs/'+doc]=text.encode()
    for n,data in files.items():
        path=ROOT/n if out is None else out/Path(n).name
        if check:
            actual=path.read_bytes()
            if not n.endswith(('.LST','.COM')):actual=actual.replace(b'\r\n',b'\n')
            if actual!=data:raise ValueError('Regenerate '+n)
        else:
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true')
    p.add_argument('--out',type=Path);args=p.parse_args();generate(args.check,args.out)
