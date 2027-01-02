# SUPEROM5 Wi-Fi: trampoline at E148 v1.1 0x6142b606 (displaced: movhu d3,(0xa277bb94))
	.text
	.global	_superom5_wifi_ch_tramp

# Calls _superom5_wifi_select_ch(stock_ch=d3), stores returned channel into d3,
# executes the displaced 6-byte store, and jumps back to 0x6142b60c.
_superom5_wifi_ch_tramp:
	add	-32,sp
	mov	d0,(12,sp)
	mov	d1,(16,sp)
	mov	a0,(20,sp)
	mov	a1,(24,sp)
	mov	mdr,d0
	mov	d0,(28,sp)
	mov	d3,d0
	call	_superom5_wifi_select_ch,[],0
	mov	d0,d3
	mov	(28,sp),d0
	mov	d0,mdr
	mov	(12,sp),d0
	mov	(16,sp),d1
	mov	(20,sp),a0
	mov	(24,sp),a1
	add	32,sp
	.byte	0xfc,0x8f,0x94,0xbb,0x77,0xa2	# displaced: movhu d3,(0xa277bb94)
	jmp	superom5_wifi_ch_back
