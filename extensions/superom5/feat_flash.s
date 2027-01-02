# SUPEROM5 Flash: Focus Stacking all-lens trampoline & boot refresh thunk for E148 v1.1
	.text
	.global	_superom5_fs_lens_tramp
	.global	_superom5_refresh_fs_lens

# Displaced 6 bytes at 0x60d07183 (entirely inside 16-byte icache line 0x60d07180..0x60d0718f):
#   0x60d07183: fa 25 14 03    mov   (788,a1),a1
#   0x60d07187: f0 f1          calls (a1)
# Executes the stock lens capability query cleanly, then checks the electronic MFT lens mounted
# byte at 0xa26d98be. If == 1, clears d0 so 0x60d07189 (cmp 0,d0; beq 0x60d0718e; clr d2) keeps
# d2 = 1 (id=1355 = 1). If no electronic lens is mounted, leaves stock d0 untouched.
_superom5_fs_lens_tramp:
	mov	(788,a1),a1
	calls	(a1)
	mov	0xa26d98be,a0
	movbu	(a0),d1
	cmp	1,d1
	bne	1f
	clr	d0
1:
	jmp	superom5_fs_lens_back

# Tail-calls 0x60d0716d once after hook_commit() so id=1355 updates for an already-mounted lens.
_superom5_refresh_fs_lens:
	jmp	superom5_fs_lens_refresh
