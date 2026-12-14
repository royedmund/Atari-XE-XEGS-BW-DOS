; Ice-T PICO V0.3 extensions, GPL-3.0; original engine Itay Chamiel.
; Called with A=CSI final, qmark=0. Unknown commands return untouched.
; Handled commands discard dispatcher return address before fincmnd.
vt03_dispatch
    cmp #$4c ; IL
    bne vt03_not_il
    jmp vt03_il
vt03_not_il
    cmp #$4d ; DL
    bne vt03_not_dl
    jmp vt03_dl
vt03_not_dl
    cmp #$40 ; ICH
    bne vt03_not_ich
    jmp vt03_ich
vt03_not_ich
    cmp #$50 ; DCH
    bne vt03_not_dch
    jmp vt03_dch
vt03_not_dch
    cmp #$58 ; ECH
    bne vt03_not_ech
    jmp vt03_ech
vt03_not_ech
    cmp #$47 ; CHA
    bne vt03_not_cha
    jmp vt03_cha
vt03_not_cha
    cmp #$64 ; VPA
    bne vt03_not_vpa
    jmp vt03_vpa
vt03_not_vpa
    cmp #$45 ; CNL
    bne vt03_not_cnl
    jmp vt03_cnl
vt03_not_cnl
    cmp #$46 ; CPL
    bne vt03_not_cpl
    jmp vt03_cpl
vt03_not_cpl
    cmp #$73
    bne vt04_not_save
    lda tx
    sta vt04_saved_x
    lda ty
    sta vt04_saved_y
    jmp vt03_done
vt04_not_save
    cmp #$75
    bne vt04_not_restore
    lda vt04_saved_x
    sta tx
    lda vt04_saved_y
    sta ty
    jmp vt03_done
vt04_not_restore
    cmp #$60
    bne vt04_not_hpa
    jmp vt03_cha
vt04_not_hpa
    cmp #$61
    bne vt04_not_hpr
    lda #$43
    rts
vt04_not_hpr
    cmp #$65
    bne vt04_not_vpr
    lda #$42
vt04_not_vpr
    rts
vt03_cnl
    lda #0
    sta tx
    lda #$42
    rts
vt03_cpl
    lda #0
    sta tx
    lda #$41
    rts
vt03_cha
    jsr vt03_count
    sec
    sbc #1
    cmp #80
    bcc vt03_cha_ok
    lda #79
vt03_cha_ok
    sta tx
    jmp vt03_done
vt03_vpa
    jsr vt03_count
    cmp #25
    bcc vt03_vpa_ok
    lda #24
vt03_vpa_ok
    sta ty
    jsr vt04_origin_row
    jmp vt03_done
vt03_il
    lda #0
    beq vt03_line
vt03_dl
    lda #1
vt03_line
    sta vt03_mode
    lda ty
    cmp scrltop
    bcc vt03_line_done
    cmp scrlbot
    bcc vt03_line_inside
    bne vt03_line_done
vt03_line_inside
    jsr vt03_count
    sta vt03_n
    lda scrlbot
    sec
    sbc ty
    clc
    adc #1
    cmp vt03_n
    bcs vt03_line_count_ok
    sta vt03_n
vt03_line_count_ok
    lda scrltop
    sta vt03_saved_top
    lda finescrol
    sta vt03_saved_fine
    lda #0
    sta finescrol
    jsr vt03_wait_scroll
    lda ty
    sta scrltop
vt03_line_loop
    lda vt03_mode
    bne vt03_line_down
    jsr scrlup
    jmp vt03_line_wait
vt03_line_down
    jsr scrldown
vt03_line_wait
    jsr vt03_wait_scroll
    dec vt03_n
    bne vt03_line_loop
    lda vt03_saved_top
    sta scrltop
    lda vt03_saved_fine
    sta finescrol
vt03_line_done
    jmp vt03_done
vt03_wait_scroll
    jsr scvbwta
vt03_wait_draw
    lda crsscrl
    bne vt03_wait_draw
    rts

; Character operations preserve existing rendered attributes by moving
; the actual four-bit bitmap cells and the ASCII mirror in tandem.
; Only standard 80-column lines: DEC double-width/height is not edited.
vt03_ich
    lda #0
    beq vt03_chars
vt03_dch
    lda #1
    bne vt03_chars
vt03_ech
    lda #2
vt03_chars
    sta vt03_mode
    lda ty
    tax
    dex
    lda lnsizdat,x
    beq vt03_char_normal
    cmp #4
    bcs vt03_char_normal
    jmp vt03_done
vt03_char_normal
    lda tx
    cmp #80
    bcc vt03_char_in
    jmp vt03_done
vt03_char_in
    jsr vt03_count
    sta vt03_n
    lda #80
    sec
    sbc tx
    cmp vt03_n
    bcs vt03_char_n_ok
    sta vt03_n
vt03_char_n_ok
    jsr vt03_wait_scroll
    lda ty
    asl a
    tax
    lda linadr,x
    sta vt03_lineptr
    lda linadr+1,x
    sta vt03_lineptr+1
    dex
    dex
    lda txlinadr,x
    sta ersl
    lda txlinadr+1,x
    sta ersl+1
    lda vt03_mode
    bne vt03_char_forward
    lda #79
    sta vt03_dest
    jmp vt03_cell
vt03_char_forward
    lda tx
    sta vt03_dest
vt03_cell
    lda #255
    sta vt03_src
    lda vt03_mode
    beq vt03_cell_insert
    cmp #2
    beq vt03_cell_blank
    lda vt03_dest
    clc
    adc vt03_n
    cmp #80
    bcs vt03_cell_blank
    jmp vt03_cell_source
vt03_cell_insert
    lda vt03_dest
    sec
    sbc vt03_n
    bcc vt03_cell_blank
    cmp tx
    bcc vt03_cell_blank
vt03_cell_source
    sta vt03_src
    tay
    lda (ersl),y
    jmp vt03_cell_mirror
vt03_cell_blank
    lda #32
vt03_cell_mirror
    ldy vt03_dest
    sta (ersl),y
    lda vt03_lineptr
    sta cntrl
    lda vt03_lineptr+1
    sta cntrh
    lda #8
    sta vt03_rows
vt03_pixel_row
    lda #0
    sta vt03_nibble
    lda vt03_src
    cmp #255
    beq vt03_pixel_write
    lsr a
    tay
    lda (cntrl),y
    bcs vt03_pixel_low
    lsr a
    lsr a
    lsr a
    lsr a
vt03_pixel_low
    and #15
    sta vt03_nibble
vt03_pixel_write
    lda vt03_dest
    lsr a
    tay
    lda (cntrl),y
    bcs vt03_dest_low
    and #15
    sta vt03_pixold
    lda vt03_nibble
    asl a
    asl a
    asl a
    asl a
    ora vt03_pixold
    jmp vt03_pixel_store
vt03_dest_low
    and #240
    ora vt03_nibble
vt03_pixel_store
    sta (cntrl),y
    clc
    lda cntrl
    adc #40
    sta cntrl
    bcc vt03_pixel_next
    inc cntrh
vt03_pixel_next
    dec vt03_rows
    bne vt03_pixel_row
    lda vt03_mode
    bne vt03_cell_next
    lda vt03_dest
    cmp tx
    beq vt03_done
    dec vt03_dest
    jmp vt03_cell
vt03_cell_next
    inc vt03_dest
    lda vt03_mode
    cmp #2
    bne vt03_cell_end
    dec vt03_n
    beq vt03_done
vt03_cell_end
    lda vt03_dest
    cmp #80
    bcs vt03_done
    jmp vt03_cell
vt03_done
    pla
    pla
    jmp fincmnd1
vt03_count
    lda numgot
    beq vt03_count_one
    lda numstk
    beq vt03_count_one
    cmp #255
    bne vt03_count_ok
vt03_count_one
    lda #1
vt03_count_ok
    rts

; ANSI selective attribute reset. Monochrome, no colour claims.
vt03_sgr_reset
    cmp #24
    bne vt03_sgr25
    lda #0
    sta undrln
    rts
vt03_sgr25
    cmp #25
    bne vt03_sgr27
    lda #0
    sta blink
    rts
vt03_sgr27
    cmp #27
    bne vt03_sgr28
    lda #0
    sta revvid
    rts
vt03_sgr28
    cmp #28
    bne vt03_sgr_end
    lda #0
    sta invsbl
vt03_sgr_end
    rts
vt03_mode .byte 0
vt03_n .byte 0
vt03_saved_top .byte 0
vt03_saved_fine .byte 0
vt03_lineptr .word 0
vt03_src .byte 0
vt03_dest .byte 0
vt03_rows .byte 0
vt03_nibble .byte 0
vt03_pixold .byte 0

; Origin mode and bounded unsupported control strings.
vt04_home
    lda #0
    sta tx
    lda #1
    ldx vt04_origin
    beq vt04_home_set
    lda scrltop
vt04_home_set
    sta ty
    rts
vt04_origin_row
    lda vt04_origin
    beq vt04_clamp_row
    lda ty
    clc
    adc scrltop
    sec
    sbc #1
    sta ty
vt04_clamp_row
    lda vt04_origin
    beq vt04_clamp_done
    lda ty
    cmp scrltop
    bcs vt04_clamp_bottom
    lda scrltop
    sta ty
vt04_clamp_bottom
    lda ty
    cmp scrlbot
    bcc vt04_clamp_done
    lda scrlbot
    sta ty
vt04_clamp_done
    rts
vt04_string_byte
    cmp #7
    beq vt04_string_end
    cmp #24
    beq vt04_string_end
    cmp #26
    beq vt04_string_end
    cmp #$9c
    beq vt04_string_end
    cmp #27
    bne vt04_string_other
    lda #1
    sta vt04_string_esc
    rts
vt04_string_other
    cmp #92
    bne vt04_string_clear_esc
    lda vt04_string_esc
    bne vt04_string_end
vt04_string_clear_esc
    lda #0
    sta vt04_string_esc
    rts
vt04_string_end
    lda #0
    sta vt04_string
    sta vt04_string_esc
    jmp fincmnd
vt04_origin .byte 0
vt04_saved_x .byte 0
vt04_saved_y .byte 1
vt04_discard .byte 0
vt04_string .byte 0
vt04_string_esc .byte 0
