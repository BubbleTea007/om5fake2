# SUPEROM5 Shutter: ProCap L lens whitelist bypass trampoline & boot refresh thunk for E148 v1.1
	.text
	.global	_superom5_procap_lens_tramp
	.global	_superom5_refresh_procap_lens

# Displaced 7 bytes at 0x60d07227:
#   0x60d07227: 08             clr   d2
#   0x60d07228: fa 25 d8 02    mov   (728,a1),a1
#   0x60d0722c: f0 f1          calls (a1)
# Executes the stock lens query cleanly, then forces d0 = 1 so 0x60d0722e sets d2 = 1.
_superom5_procap_lens_tramp:
	clr	d2
	mov	(728,a1),a1
	calls	(a1)
	mov	1,d0
	jmp	superom5_procap_lens_back

# Tail-calls 0x60d07213 once after hook_commit() so id=1432 updates for an already-mounted lens.
_superom5_refresh_procap_lens:
	jmp	superom5_procap_lens_refresh
