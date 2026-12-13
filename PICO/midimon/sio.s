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
    ldx #4
rxcheck
    lda rxreply,x
    cmp rxmagic,x
    bne rxerror
    dex
    bpl rxcheck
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
