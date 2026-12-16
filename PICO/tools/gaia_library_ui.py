"""GAIALIB V0.1 native CIO archive routines. Only the 39 verified edit fields.

G39! + 12 raw patch-name bytes + 39 values + two rolling checksum bytes.
The D4: file is stored in the Pico's SD-backed BW-DOS disk image.
No persistent synth writes, raw SysEx or firmware changes.
"""
MAGIC=b'G39!'
RECORD_LEN=57
FILE_NAME=b'D4:GAIA.BAK\x9b'

def emit_library(a,L,E,A,I,R,far,sb,ld,st,js,jmp,text,reply,offsets,ui):
    def ptr(p,label):
        a.lo(0xa9,label);st(p);a.lo(0xa9,label,True);st(p+1)
    def cio(command):
        sb(0x352,command);I(0xa2,16);js(0xe456);E(0xd8,0x98)
    def size(n):
        sb(0x358,n);sb(0x359,0)
    def open_file(mode):
        ld(0x350);I(0xc9,255);R(0xf0,f'lib_open{mode}');I(0xa9,0);jmp(f'lib_open_done{mode}');L(f'lib_open{mode}')
        ptr(0x354,'libfile');sb(0x35a,mode);sb(0x35b,0);cio(3);L(f'lib_open_done{mode}')
    def close_file():cio(12)
    def finish(note):sb('lib_note',note);jmp('select')
    L('lib_backup_prompt');text(11,0,' '*40);ld('cache');I(0xc9,1);far(0xd0,'key')
    sb('lib_pending',1);text(8,0,'OVERWRITE D4:GAIA.BAK? Y CONFIRMS'.ljust(40));jmp('key')
    L('lib_load_prompt');text(11,0,' '*40);ld('cache');I(0xc9,1);far(0xd0,'key')
    sb('lib_pending',2);text(8,0,'RESTORE TEMP CONTROLS? Y CONFIRMS'.ljust(40));jmp('key')
    L('lib_confirm');I(0xc9,0x2b);far(0xd0,'lib_cancel')
    ld('lib_pending');E(0x48);sb('lib_pending',0);E(0x68);I(0xc9,1);far(0xd0,'lib_load')
    text(8,0,'BACKING UP VERIFIED CACHE...'.ljust(40))
    for i,v in enumerate(MAGIC):I(0xa9,v);A(0x8d,'librec',i)
    for i in range(12):ld('patch_name',i);A(0x8d,'librec',4+i)
    for tone in range(3):
        I(0xa9,8+tone);js('request');I(0xc9,1);far(0xd0,'fatal')
        for field,off in enumerate(offsets):
            ld(reply+10+off);A(0x8d,'librec',16+tone*13+field)
    js('lib_checksum');ld('lib_a');A(0x8d,'librec',55);ld('lib_b');A(0x8d,'librec',56)
    js('lib_validate');I(0xc9,1);far(0xd0,'lib_file_error')
    # Keep the source bytes for mandatory exact readback verification.
    I(0xa2,0);L('lib_copy');A(0xbd,'librec');A(0x9d,'libexpect');E(0xe8);I(0xe0,RECORD_LEN);R(0xd0,'lib_copy')
    open_file(8);I(0xc9,1);far(0xd0,'lib_file_error')
    ptr(0x354,'librec');size(RECORD_LEN);cio(11);st('lib_status');close_file();I(0xc9,1);far(0xd0,'lib_file_error')
    ld('lib_status');I(0xc9,1);far(0xd0,'lib_file_error')
    js('lib_read');I(0xc9,1);far(0xd0,'lib_file_error')
    I(0xa2,0);L('lib_compare');A(0xbd,'librec');A(0xdd,'libexpect');far(0xd0,'lib_file_error')
    E(0xe8);I(0xe0,RECORD_LEN);R(0xd0,'lib_compare');finish(1)
    L('lib_load');text(8,0,'READING AND VALIDATING BACKUP...'.ljust(40))
    js('lib_read');I(0xc9,1);far(0xd0,'lib_file_error')
    js('lib_validate');I(0xc9,1);far(0xd0,'lib_file_error')
    # Restrict restore to the same patch name; archive is NOT a full patch.
    for i in range(12):ld('patch_name',i);A(0xcd,'librec',4+i);far(0xd0,'lib_file_error')
    text(8,0,'VERIFYING TEMPORARY RESTORE...'.ljust(40))
    for tone in range(3):
        I(0xa9,8+tone);js('request');I(0xc9,1);far(0xd0,'fatal')
        for field,off in enumerate(offsets):
            ld(reply+10+off);A(0x8d,'lib_current',tone*13+field)
    text(11,0,'RESTORE  ')
    sb('lib_index',0);js('lib_progress')
    L('lib_restore_loop')
    A(0xae,'lib_index');A(0xbd,'librec',16);A(0xdd,'lib_current');R(0xf0,'lib_unchanged');st('aux')
    ld('lib_index');E(0x18);I(0x69,0x20);js('request');I(0xc9,1);far(0xd0,'edit_error')
    sb('dirty',1);L('lib_unchanged');A(0xee,'lib_index');js('lib_progress');ld('lib_index');I(0xc9,39);R(0xd0,'lib_restore_loop')
    finish(2)
    L('lib_progress');ui.progress(11,9,'lib_index',39);E(0x60)
    L('lib_file_error');finish(3)
    L('lib_cancel');sb('lib_pending',0);finish(4)
    L('lib_read');open_file(4);I(0xc9,1);far(0xd0,'lib_read_fail')
    ptr(0x354,'librec');size(RECORD_LEN);cio(7);I(0xc9,1);far(0xd0,'lib_read_close')
    # Require EOF immediately after the record, rejecting trailing bytes.
    ptr(0x354,'lib_extra');size(1);cio(7);I(0xc9,136);far(0xd0,'lib_read_close')
    close_file();I(0xc9,1);far(0xd0,'lib_read_fail');I(0xa9,1);E(0x60)
    L('lib_read_close');close_file()
    L('lib_read_fail');I(0xa9,0);E(0x60)
    L('lib_validate')
    for i,v in enumerate(MAGIC):ld('librec',i);I(0xc9,v);far(0xd0,'lib_invalid')
    I(0xa2,0);L('lib_bounds');A(0xbd,'librec',16);A(0xdd,'lib_max');far(0xb0,'lib_invalid')
    E(0xe8);I(0xe0,39);R(0xd0,'lib_bounds')
    js('lib_checksum');ld('lib_a');A(0xcd,'librec',55);R(0xd0,'lib_invalid')
    ld('lib_b');A(0xcd,'librec',56);R(0xd0,'lib_invalid');I(0xa9,1);E(0x60)
    L('lib_invalid');I(0xa9,0);E(0x60)
    L('lib_checksum');sb('lib_a',0);sb('lib_b',0);I(0xa2,0)
    L('lib_sum');ld('lib_a');E(0x18);A(0x7d,'librec');st('lib_a');E(0x18);A(0x6d,'lib_b');st('lib_b')
    E(0xe8);I(0xe0,55);R(0xd0,'lib_sum');E(0x60)
    L('libfile');E(*FILE_NAME)
    L('librec');E(*MAGIC,*([0]*(RECORD_LEN-4)))
    L('libexpect');E(*([0]*RECORD_LEN))
    L('lib_current');E(*([0]*39))
    L('patch_name');E(*([0]*12))
    L('lib_max');E(*( [7]+[128]*12)*3)
    for name in ('lib_a','lib_b','lib_pending','lib_note','lib_status','lib_extra','lib_index'):L(name);E(0)
