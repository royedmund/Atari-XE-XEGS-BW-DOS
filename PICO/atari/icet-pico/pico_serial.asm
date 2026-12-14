; Ice-T PICO V0.2 transport, GPL-3.0. Original Ice-T by Itay Chamiel.
; Original 850 minibuf reservation, no extra zero-page variables.
; Firmware V0.5.6: device $6D, $69/$6A/$6B, AUX2=$54, 9600 8N1.
pico_open
    lda pico_opened
    beq pico_new_open
    ldy #1
    rts
pico_new_open
    ; Discover state before requesting ownership. Never adopt or close an
    ; existing raw session which belongs to another client.
    lda #1
    sta pico_open_error
    lda #0
    sta pico_aux
    lda #$69
    jsr pico_short
    bcs pico_open_bad
    lda pico_reply+5
    beq pico_discovered
    cmp #1
    bne pico_not_raw
    lda #2
    bne pico_state_error
pico_not_raw
    cmp #2
    bne pico_unknown_state
    lda #3
    bne pico_state_error
pico_unknown_state
    lda #5
pico_state_error
    sta pico_open_error
    jmp pico_open_bad
pico_discovered
    lda #4
    sta pico_open_error
    lda #1
    sta pico_attempted
    sta pico_aux
    lda #$69
    jsr pico_short
    bcs pico_open_bad
    lda #5
    sta pico_open_error
    lda pico_reply+5
    cmp #1
    bne pico_open_bad
    lda pico_reply+6
    bne pico_open_bad
    lda pico_reply+7
    cmp #1
    bne pico_open_bad
    lda #1
    sta pico_opened
    lda #0
    sta pico_left
    sta pico_count
    sta pico_count+1
    sta pico_idle
    sta pico_open_error
    ldy #1
    rts
pico_open_bad
    ldy #144
    rts

; Close then cold start. If no ACK, wait longer than the 10s raw lease.
pico_close
    lda pico_attempted
    beq pico_close_done
    lda #0
    sta pico_opened
    sta pico_attempted
    sta pico_count
    sta pico_count+1
    sta pico_left
    ; A rejected OPEN may never have acquired raw ownership. If the
    ; read-only discovery shows deployment or quarantine, no CLOSE needed.
    lda #0
    sta pico_aux
    lda #$69
    jsr pico_short
    bcs pico_close_try
    lda pico_reply+5
    beq pico_close_done
    cmp #2
    beq pico_close_done
pico_close_try
    lda #3
    sta pico_aux
    lda #$69
    jsr pico_short
    bcs pico_close_wait
    lda pico_reply+5
    cmp #2
    beq pico_close_done
pico_close_wait
    lda #14
    sta pico_seconds
pico_wait_outer
    lda $14
    sta pico_tick
pico_wait_inner
    lda $14
    sec
    sbc pico_tick
    cmp #60
    bcc pico_wait_inner
    dec pico_seconds
    bne pico_wait_outer
pico_close_done
    ldy #1
    rts

; Return cached bytes first, to handle the original ring wrap correctly.
pico_status
    lda pico_left
    bne pico_status_ready
    ; Back off only after an empty reply. Do not delay buffered traffic.
    lda pico_idle
    beq pico_poll_now
    lda $14
    sec
    sbc pico_last_poll
    cmp #2
    bcs pico_poll_now
    lda #0
    jmp pico_status_ready
pico_poll_now
    lda #0
    sta pico_aux
    lda #68
    sta pico_len
    lda #$6b
    jsr pico_sio
    bcc pico_poll_ok
    jmp pico_abort
pico_poll_ok
    lda pico_rx_reply
    cmp #$54
    bne pico_status_bad
    lda pico_rx_reply+1
    cmp #1
    bne pico_status_bad
    lda pico_rx_reply+3
    bne pico_status_bad
    lda pico_rx_reply+2
    cmp #65
    bcs pico_status_bad
    sta pico_left
    lda #0
    sta pico_offset
    sta pico_idle
    lda pico_left
    bne pico_status_ready
    lda $14
    sta pico_last_poll
    lda #1
    sta pico_idle
    lda #0
pico_status_ready
    sta pico_count
    lda #0
    sta pico_count+1
    ldx #$20
    ldy #1
    rts
pico_status_bad
    jmp pico_abort

; Exact-length copy. Leave bcount unchanged until next status, as buffdo
; uses the original count to advance bufput after CIO read.
pico_read
    lda icblh+$20
    bne pico_read_bad
    lda icbll+$20
    beq pico_read_bad
    cmp pico_left
    bcc pico_read_ok
    beq pico_read_ok
pico_read_bad
    jmp pico_abort
pico_read_ok
    sta pico_n
    lda icbal+$20
    sta pico_store+1
    lda icbah+$20
    sta pico_store+2
    ldx pico_offset
    ldy #0
pico_copy
    lda pico_rx_reply+4,x
pico_store
    sta $ffff,y
    inx
    iny
    cpy pico_n
    bne pico_copy
    stx pico_offset
    lda pico_left
    sec
    sbc pico_n
    sta pico_left
    ldx #$20
    ldy #1
    rts

; CIO single byte in A when length zero; otherwise IOCB2 block.
pico_write
    sta pico_byte
    lda icblh+$20
    bne pico_write_bad
    lda icbll+$20
    beq pico_write_single
    cmp #65
    bcs pico_write_bad
    sta pico_n
    lda icbal+$20
    sta pico_load+1
    lda icbah+$20
    sta pico_load+2
    lda #0
    sta pico_txpos
pico_write_loop
    ldx pico_txpos
pico_load
    lda $ffff,x
    jsr pico_tx
    inc pico_txpos
    lda pico_txpos
    cmp pico_n
    bcc pico_write_loop
    ldx #$20
    ldy #1
    rts
pico_write_single
    lda pico_byte
    jsr pico_tx
    ldx #$20
    ldy #1
    rts
pico_write_bad
    jmp pico_abort
pico_tx
    sta pico_aux
    lda #$6a
    jsr pico_short
    bcs pico_tx_bad
    lda pico_reply+5
    cmp #1
    bne pico_tx_bad
    lda pico_reply+6
    bne pico_tx_bad
    rts
pico_tx_bad
    jmp pico_abort

pico_short
    pha
    lda #8
    sta pico_len
    pla
    jsr pico_sio
    bcs pico_bad
    lda pico_reply
    cmp #$54
    bne pico_bad
    lda pico_reply+1
    cmp #$52
    bne pico_bad
    lda pico_reply+2
    cmp #$4d
    bne pico_bad
    lda pico_reply+3
    cmp #$21
    bne pico_bad
    lda pico_reply+4
    cmp #1
    bne pico_bad
    clc
    rts
pico_sio
    sta $302
    lda #$6d
    sta $300
    lda #1
    sta $301
    sta $306
    lda #$40
    sta $303
    lda pico_len
    cmp #68
    beq pico_rx_ptr
    lda #<pico_reply
    sta $304
    lda #>pico_reply
    jmp pico_ptr_done
pico_rx_ptr
    lda #<pico_rx_reply
    sta $304
    lda #>pico_rx_reply
pico_ptr_done
    sta $305
    lda #0
    sta $307
    sta $309
    lda pico_len
    sta $308
    lda pico_aux
    sta $30a
    lda #$54
    sta $30b
    jsr $e459
    cld
    lda $303
    cmp #1
    bne pico_bad
    clc
    rts
pico_bad
    sec
    rts

; An ambiguous read/write must not silently advance the VT buffer.
; Close, red border, SELECT, then original cleanup and Atari cold start.
pico_abort
    jsr pico_close
    lda #$34
    sta 712
    sta $d01a
pico_abort_wait
    lda $d01f
    and #2
    bne pico_abort_wait
    jmp doquit
pico_key_disabled
    lda #255
    sta 764
    lda #14
    sta dobell
    rts

pico_open_error .byte 0
pico_opened .byte 0
pico_attempted .byte 0
pico_count .word 0
pico_left .byte 0
pico_offset .byte 0
pico_n .byte 0
pico_txpos .byte 0
pico_byte .byte 0
pico_aux .byte 0
pico_len .byte 0
pico_seconds .byte 0
pico_tick .byte 0
pico_idle .byte 0
pico_last_poll .byte 0
pico_clock_second .byte 255
pico_reply .ds 8
pico_rx_reply .ds 68
