; BW-DOS RS232.SYS R: HANDLER
; INCLUDING PATCH FOR 850/FUJINET

         ICL '_SYSEQU.ICL'

BOOTBUF  EQU $500

         BLK DOS $3800
         ICL '_TSTBW15.ICL'
         JSR _PRINT
         DTA B($9B),C'Load R: Handler',B($9B,$00)

; SET JUMP FOR PATCH CHECK
         LDA DOSINI
         STA OLDDINI+1
         LDA DOSINI+1
         STA OLDDINI+2

; GET LOAD DATA
         LDA #$50
         STA DDEVIC
         LDA #$01
         STA DUNIT
         LDA #$3F
         STA DCMND
         LDA #$40
         STA DSTATS
         LDA >BOOTBUF
         STA DBUFA+1
         LDA <BOOTBUF
         STA DBUFA
         LDA #3
         STA DTIMLO
         LDA #12
         STA DBYT
         LDA #0
         STA DBYT+1
         STA DAUX1
         STA DAUX2
         JSR BW_SIO
         BMI ERROR

; LOAD R: HANDLER
         LDX #12
LP001    LDA BOOTBUF,X
         STA DDEVIC,X
         DEX 
         BPL LP001
         JSR BW_SIO
         BMI ERROR
         JSR BOOTBUF+6
         BCS ERROR

; HANDLER FIRST INITIALIZES ITSELF
; AND THAN CALLS DOS VECTOR, THIS
; ORDER IS WRONG AND MUST BE FIXED

; CHECK CODE FOR PATCH
         LDY #$30
LP003    LDA ORIGIN-$30,Y
         CMP (DOSINI),Y
         BNE DOSINIV
         INY
         CPY <ORIGINL+$30
         BCC LP003

; PATCH 
         LDY #$35 ; OLD JMP TO DOS VECTOR
         LDA (DOSINI),Y
         STA PDOSINI+1
         INY
         LDA (DOSINI),Y
         STA PDOSINI+2

         LDA DOSINI
         STA PHDLINI+1
         LDA DOSINI+1
         STA PHDLINI+2

         LDY #$30
LP002    LDA PATCH-$30,Y
         STA (DOSINI),Y
         INY
         CPY <PATCHL+$30
         BCC LP002         

; INIT R: HANDLER
         JSR DOSINIV

; SET CORRECT DOSINI
         LDA DOSINI
         ADC #$31
         STA DOSINI
         LDA DOSINI+1
         ADC #$00
         STA DOSINI+1

DONE     JSR _PRINT
         DTA C'Patched',B($9B,$00)
         RTS 

ERROR    TYA
         JMP (BW_FAIL)

DOSINIV  JMP (DOSINI)

         ICL '_PRINT.ICL'

; ORIGIN CODE FOR CHECKING PATCH
ORIGIN   LDA $08
         BEQ ORIGINE
OLDDINI  JMP $E474
ORIGINE  RTS
ORIGINL  EQU *-ORIGIN

; PATCH CODE FOR ORIGIN ABOVE WITH
; RIGHT ORDER OF INITIALIZATION:
; FIRST CALL DOS VECTOR,
; THAN INIT HANDLER
PATCH    RTS
PDOSINI  JSR $E474
PHDLINI  JSR $E474
         RTS
PATCHL   EQU *-PATCH

         END
