; CAROL  /  6502, Atari XL/XE.  See build.py for the assembly syntax.
; We leave the OS vertical blank handler running. The main loop polls
; RTCLOK+2, so no vectors, zero page or DOS memory have to be borrowed.
start:
    cld
    lda $022f
    pha
    lda $0230
    pha
    lda $0231
    pha
    lda $02f4
    pha
    lda $02f3
    pha
    ldx #$04
save:
    lda $02c4,x
    pha
    lda palette,x
    sta $02c4,x
    dex
    bpl save
    lda #$00
    sta $0230
    lda #$73
    sta $0231
    lda #$78
    sta $02f4
    lda #$02
    sta $02f3
    lda #$22
    sta $022f
    lda #$03
    sta $d20f
restart:
    jsr hush
    lda #$78
    sta $d208
    sta $d209
    lda #$00
    sta frame
    sta high
    sta done
    sta fetch+1
    lda #$ff
    sta $02fc
    ; GTIA PAL register. NTSC has all three standard bits high.
    lda $d014
    and #$0e
    cmp #$0e
    beq ntsc
    lda #$48
    bne select
ntsc:
    lda #$5e
select:
    sta fetch+2
    ldx #$27
caption:
    lda playing,x
    sta $7798,x
    dex
    bpl caption
    jsr next
wait:
    lda $14
sync:
    cmp $14
    beq sync
    lda #$00
    sta $4d
    lda $02fc
    cmp #$1c
    bne key
    jmp exit
key:
    cmp #$0c
    bne playingtest
    jmp restart
playingtest:
    lda done
    bne wait
    ; Gentle decay. Off events always mute immediately.
    lda frame
    and #$03
    bne due
    ldx #$04
decay:
    lda level,x
    cmp #$a5
    bcc quiet
    dec level,x
    lda level,x
    sta $d203,x
quiet:
    dex
    dex
    dex
    dex
    bpl decay
due:
    lda whenhi
    cmp high
    bne tick
    lda whenlo
    cmp frame
    bne tick
    jsr read
    cmp #$ff
    beq finished
    tax
    ; X = 0 for bass (AUDF1+2), 4 for lead (AUDF3+4).
    ; Low channel controls stay silent. Avoid STIMER on individual
    ; notes, since it would also reset the other part's oscillator.
    jsr read
    sta $d200,x
    jsr read
    sta $d202,x
    jsr read
    sta level,x
    sta $d203,x
    jsr read
    tay
    lda level,x
    beq unlit
    lda frame
    and #$07
    tax
    lda colours,x
    sta $02c7
    ldx #$0f
    bne paint
unlit:
    ldx #$07
paint:
    lda tiles,x
    sta $7800,y
    dey
    dex
    txa
    and #$07
    cmp #$07
    bne paint
    jsr next
    jmp due
tick:
    inc frame
    bne again
    inc high
again:
    jmp wait
finished:
    jsr hush
    inc done
    ldx #$27
greeting:
    lda merry,x
    sta $7798,x
    dex
    bpl greeting
    jmp wait

; Read a 16-bit frame number. The operand of LDA below is the
; writable stream cursor. This code must live in RAM.
next:
    jsr read
    sta whenlo
    jsr read
    sta whenhi
    rts
read:
fetch:
    lda $4800
    inc fetch+1
    bne got
    inc fetch+2
got:
    rts
hush:
    lda #$00
    sta $d201
    sta $d203
    sta $d205
    sta $d207
    sta level
    sta level+4
    ; Reset every dynamic ornament, including on mid-song restart.
    ldy #$7f
reset:
    tya
    and #$07
    tax
    lda tiles,x
    sta $7800,y
    dey
    cpy #$07
    bne reset
    rts
exit:
    jsr hush
    lda #$00
    sta $d208
    sta $d209
    lda #$ff
    sta $02fc
    ldx #$00
restore:
    pla
    sta $02c4,x
    inx
    cpx #$05
    bne restore
    pla
    sta $02f3
    pla
    sta $02f4
    pla
    sta $0231
    pla
    sta $0230
    pla
    sta $022f
    rts
