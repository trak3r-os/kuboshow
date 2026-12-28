; A WHDLoad slave of our own, with no game behind it: it changes the screen colour for ever.
; It only exists to check that WHDLoad's TimeOut and QuitKey bring the Amiga back without a person.
; vasmm68k_mot -Fhunkexe -kick1hunks -nosym -o WhdTest.slave whdtest.asm
_base	moveq	#-1,d0			; ws_Security
	rts
	dc.b	"WHDLOADS"		; ws_ID
	dc.w	10			; ws_Version
	dc.w	0			; ws_Flags
	dc.l	$80000			; ws_BaseMemSize
	dc.l	0			; ws_ExecInstall
	dc.w	start-_base		; ws_GameLoader
	dc.w	0			; ws_CurrentDir
	dc.w	0			; ws_DontCache
	dc.b	0			; ws_keydebug
	dc.b	$59			; ws_keyexit (F10)
	dc.l	0			; ws_ExpMem
	dc.w	name-_base		; ws_name
	dc.w	copy-_base		; ws_copy
	dc.w	info-_base		; ws_info
name	dc.b	"KuboShow test slave",0
copy	dc.b	"2026",0
info	dc.b	"colour bars, no game",0
	even

start	lea	$dff000,a6
	lea	level2(pc),a0
	move.l	a0,$68.w
	lea	level3(pc),a0
	move.l	a0,$6c.w
	move.w	#$c028,$9a(a6)		; PORTS and VERTB on: WHDLoad looks at its timer and quit key on interrupts
	move.w	#$2000,sr
	moveq	#0,d7
frame	move.l	$4(a6),d0		; wait for line 0
	and.l	#$1ff00,d0
	bne.s	frame
.out	move.l	$4(a6),d0
	and.l	#$1ff00,d0
	beq.s	.out
	addq.w	#1,d7
	move.w	d7,d0
	lsr.w	#3,d0
	and.w	#$fff,d0
	move.w	d0,$180(a6)
	bra.s	frame

level2	tst.b	$bfed01			; acknowledge CIA-A, keep its alarm (the timeout) as it is
	move.w	#$0008,$dff09c
	move.w	#$0008,$dff09c
	rte

level3	move.w	#$0020,$dff09c		; vertical blank, as any game has
	move.w	#$0020,$dff09c
	rte
