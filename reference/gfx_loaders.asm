; ============================================================
;  Gfx entry loaders - header comments for bank_80.asm
;  Paste each block over the existing header above its label.
;  (Comment-only file; nothing here assembles to code.)
;
;  The family at a glance:
;
;    GetGfxEntryPtr                 index -> ROM pointer to the entry's data
;    DecompressGfxEntryToVram       entry is LZ-compressed -> straight into VRAM
;    DecompressGfxEntryToWram(7E)   entry is LZ-compressed -> into WRAM
;    CopyGfxRectToWram              entry is RAW tiles     -> WRAM  (no GetGfxEntryPtr inside)
;    WriteTileRectToVram            RAW tiles in ROM/WRAM  -> VRAM sprite sheet
;
;  An entry has no "type" flag.  Whether it is LZ data or raw
;  tiles is decided purely by which function the caller feeds
;  it to.  Entry $0F (cursor tile) is LZ; entries $0D and $04-$0C
;  (health tiles, portraits) are read raw.
; ============================================================


; --------------------------------------------------------
;  GetGfxEntryPtr   (80BC34)
;    Looks up a graphics entry in the pointer table at $8B:8000
;    (4 bytes per entry: low word, then high word).
;    IN:   A = entry index                (16-bit A/X/Y)
;    OUT:  X = address of the entry data  (low word + $8000)
;          A = bank                       (high word + $8B + carry)
;          Y and DP are preserved (it saves them and sets DP=0).
;    Scratch: zp_2A..zp_2C are overwritten.
;    It only finds the data; it does not know whether the entry
;    is compressed or raw.
; --------------------------------------------------------


; --------------------------------------------------------
;  CopyGfxEntryToWramRaw   (80BC6B, currently unlabeled)
;    Copies a RAW entry to WRAM.  Entry format: 2-byte little-
;    endian byte count, then that many bytes.
;    IN:   A = entry index
;          X = dest address (low 16)
;          Y = dest bank
;    OUT:  A = bytes copied (also in Y); X = 0
;    Dest is written as [zp_2E],Y with a 16-bit Y, so no bank
;    wrap on the dest.  Source wraps with the usual $80 rebase.
;    No callers found in bank 80.
; --------------------------------------------------------


; --------------------------------------------------------
;  DecompressGfxEntryToWram7E_Far   (80BCC2, currently unlabeled)
;    JSL-able wrapper: PHB / PHK / PLB, JSR
;    DecompressGfxEntryToWram7E, PLB, RTL.
;    Same IN/OUT as DecompressGfxEntryToWram7E (Y is forced to
;    $7E); runs with DB = $80.  No JSR/JMP callers in bank 80,
;    so it is presumably entered with JSL from another bank.
; --------------------------------------------------------


; --------------------------------------------------------
;  DecompressGfxEntryToWram7E   (80BCCA)
;    Sets Y = $7E and falls into DecompressGfxEntryToWram.
; --------------------------------------------------------

; --------------------------------------------------------
;  DecompressGfxEntryToWram   (80BCCD)
;    Decompresses an LZ entry (format: see DecompressToVram)
;    into WRAM.
;    IN:   A = entry index
;          X = dest address (low 16)
;          Y = dest bank           (ignored by the ...7E entry)
;    OUT:  X = address just past the last byte written
;          Y = bank of that address
;          A clobbered.  DP is set to 0 for the call and restored.
;    Keep the destination inside one bank: if the running dest
;    pointer passes $FFFF it continues at (bank+1):$8000, not
;    :$0000 (data_80F437 is $80 for every bank).  X/Y returned
;    follow the same rule.
;    Uses tmp32 and the 4KB LZ window at $7E:2000-$2FFF.
;    Every output byte is written to the dest AND to the window.
; --------------------------------------------------------


; --------------------------------------------------------
;  DecompressGfxEntryToVram   (80BD06)
;    Decompresses an LZ entry (format: see DecompressToVram)
;    straight into VRAM.
;    IN:   A = entry index
;          X = VRAM WORD address to start writing at
;    OUT:  X = VRAM word address just past the data
;              (X_in + decompressed size / 2)
;          Y = decompressed size in bytes
;          A clobbered.
;    Requirements: DP = 0 (this one does not set it), forced
;    blank or VBlank (it writes $2118/$2119 directly), and VMAIN
;    already set to increment after the HIGH byte ($80 / $81).
;    Uses tmp32 and the 4KB LZ window at $7E:2000-$2FFF.
;    Example: InitHudCursors loads entry $0F to
;    vramDmaVmaddAB + $1FF0, i.e. sprite tile $1FF.
; --------------------------------------------------------


; --------------------------------------------------------
;  DecompressToVram   (80BD26)   - the LZ decoder, VRAM output
;    Stack args (S+1/S+2 = return address):
;      $03,S  LZ window address (always $2000; bank is always $7E)
;      $05,S  VRAM word address  -> VMADDL ($2116)
;      $07,S  source address (low 16)
;      $09,S  source bank
;    OUT:  Y = bytes output (also stored in decompOutLen $16A1)
;    Caller pops the 4 words.
;
;    Source stream format:
;      word   output size in bytes (little endian)
;      then tokens, driven by control bytes (8 tokens each,
;      bit 0 first):
;        bit = 1  literal : 1 byte, output as-is
;        bit = 0  match   : 2 bytes b0,b1
;                           pos = ((b1 << 8) | b0) & $0FFF
;                           len = (b1 >> 4) + 3          (3..18)
;                           copies len bytes from window[pos...]
;      The window is a 4KB ring, zero-filled at the start; the
;      write pointer starts at 0 and every output byte is also
;      stored at the write pointer (wrapping at $1000).  pos is
;      an ABSOLUTE index into the window, not a distance back.
;      Decoding stops as soon as "output size" bytes are out.
;
;    You do not need a compressor to make a valid entry: write
;    the size word, then for every 8 bytes of data put one $FF
;    control byte followed by those 8 bytes (all literals).
;    A single 32-byte tile is 2 + 4*(1+8) = 38 bytes.
;
;    Bytes go out through StreamByteToVram in pairs, so keep the
;    output size even.  Uses zp_10..zp_14, zp_1C..zp_26, zp_28,
;    zp_29, zp_33, tmp32.
; --------------------------------------------------------


; --------------------------------------------------------
;  DecompressToWram   (80BE69)   - the same decoder, WRAM output
;    Stack args:
;      $03,S  LZ window address ($2000, bank $7E)
;      $05,S  dest address (low 16)
;      $07,S  source address (low 16)
;      $09,S  source bank
;    Y (register, on entry) = dest bank.
;    OUT:  Y = bytes output.
;    Same stream format as DecompressToVram.
;    Each output byte is written to dest [zp_18] and to the
;    window [zp_1C].  Source and dest pointers rebase to $8000
;    when they cross a bank boundary (data_80F437).
;
;    Mod note: the INSERT block that clears gameModeFlags
;    (when modFlags bit 0 and gameModeFlags bit 0 are set) sits
;    on the fall-through path taken when the last output byte
;    was a LITERAL.  When the stream ends on a match, the code
;    jumps to sub_80BF04, past the INSERT block, so the hook
;    does not run.
; --------------------------------------------------------


; --------------------------------------------------------
;  StreamByteToVram   (80BE52)
;    IN: A (8-bit) = next output byte.
;    Buffers the first byte of each pair in zp_29; on the second
;    byte writes buffered -> VMDATAL and new -> VMDATAH, so VMAIN
;    must increment after $2119.  vramByteToggle ($28) tracks the
;    phase and is NOT reset between decodes, so an odd-sized output
;    would leave a pending byte that pairs with the next call's
;    first byte.
; --------------------------------------------------------


; --------------------------------------------------------
;  WriteTileRectToVram   (vramwr_808F7B, 808F7B)
;    Blits a rectangle of RAW 4bpp tiles into the sprite sheet.
;    Source is any 24-bit address (ROM or WRAM); nothing is
;    decompressed.
;    Stack args (S+1/S+2 = return address):
;      $03,S  source bank
;      $05,S  source address (low 16)
;      $07,S  rows           (tiles tall)
;      $09,S  tiles per row  (tiles wide)
;      $0B,S  first tile number in the sprite sheet
;             -> VRAM word address = vramDmaVmaddAB + tile * 16
;    Source is packed, row-major (32 bytes per tile).  Each dest
;    row is $100 words apart (16 tiles per sprite-sheet row), so
;    the rectangle keeps its 2D shape in the sheet.
;    Caller pops the 5 words.  Needs forced blank / VBlank and
;    VMAIN incrementing after $2119 (it writes 16-bit words to
;    $2118).  X and Y are stored to zp_6C/zp_6E but not used.
;    Only caller: sub_80A115, which decompresses an entry to
;    $7E:8000 and then blits it here.
; --------------------------------------------------------
