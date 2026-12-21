; Pico MIDI receive service: device $6D, command R ($52).
; Input A = AUX1: 0 discover, 1 drain/renew lease, 2 discard/stop.
; Output A = 1 success, 0 invalid response or OS SIO error.
SIOV = $e459
DDEVIC = $0300
DUNIT = $0301
DCOMND = $0302
DSTATS = $0303
DBUFLO = $0304
DTIMLO = $0306
DUNUSE = $0307
DBYTLO = $0308
DAUX1 = $030a
DAUX2 = $030b
rxquery
    sta DAUX1
    mva #$6d DDEVIC
    mva #1 DUNIT
    mva #$52 DCOMND
    ; Before SIO, $40 means read from the Pico into Atari RAM.
    ; After SIO the same location holds the OS completion status.
    mva #$40 DSTATS
    mwa #rxreply DBUFLO
    mva #2 DTIMLO
    mva #0 DUNUSE
    mwa #64 DBYTLO
    mva #0 DAUX2
    jsr SIOV
    cld
    lda DSTATS
    cmp #1
    bne rxerror
    ; Check all five signature bytes backwards, including version 1.
    ; Only interpret fields after both transport and signature pass.
    ldx #4
rxcheck
    lda rxreply,x
    cmp rxmagic,x
    bne rxerror
    dex
    bpl rxcheck
    ; A 16-byte header leaves 48 bytes for up to six eight-byte records.
    ; Byte 7 counts events still queued, up to the ring capacity of 128.
    lda rxreply+6
    cmp #7
    bcs rxerror
    lda rxreply+7
    cmp #129
    bcs rxerror
    lda #1
    rts
rxerror
    lda #0
    rts
rxmagic .by "RXM!",1
rxreply .ds 64
