# Heroes IV Complete 3.0 WoW, English GOG. All addresses are virtual.
# These routines supplement the original game. Rebuild with tools/assemble.py.
.intel_syntax noprefix
.code32
.text

# In the linked build the game stays at its fixed image base and Windows
# can relocate the DLL. Route calls to the game through DLL-local constants.
.macro game op, destination
.ifdef LINKED
    \op dword ptr [.Ltarget\@]
    .pushsection .rdata,"a"
    .balign 4
.Ltarget\@: .long \destination
    .popsection
.else
    \op \destination
.endif
.endm

# The editor stores an unsigned magnitude and a separate action direction.
# A save stores the low byte/word of the *product*. Only a non-zero
# decrease needs its high bits restored. Signed extension alone would
# turn large increases into decreases (and vice versa).
.global load_stat
load_stat:
    movzx edx, dl
    test edx, edx
    jz 1f
    cmp dword ptr [edi+0x14], 0
    jge 1f
    sub edx, 256
1:  ret

.global load_population
load_population:
    movzx eax, ax
    test eax, eax
    jz 1f
    cmp dword ptr [edi+0x10], 0
    jge 1f
    sub eax, 65536
1:  ret

# Reset even when resuming an old game with a stale idle counter.
.global hire
hire:
    mov byte ptr [ebp+0x48], 1
    mov dword ptr [ebp+0x4c], 0
    mov byte ptr [esp+4+0xd8], 0x17   # restore caller's unwind state
    ret

.global tavern_day
tavern_day:
    xor eax, eax
    cmp byte ptr [ecx+0x48], al
    je 1f
    inc dword ptr [ecx+0x4c]
    cmp dword ptr [ecx+0x4c], 7
    jl 2f
    mov byte ptr [ecx+0x48], al
1:  mov [ecx+0x4c], eax
2:  ret

# Bit 8 is the Prison. The built mask starts at +a4, allowed at +cc.
.global prison
prison:
    # Never remove a Prison that the designer explicitly placed.
    test byte ptr [ebp+0xcd], 1
    jz 1f
    or ah, 1
1:  mov [ebp+0xa4], eax
    ret

# The forecast and its town subtotal use different stack frames.
# Include occupants in the same seven-resource vector as the buildings.
# ecx = town; edx = vector; eax = day. Stack offsets include our return PC.
.global forecast, breakdown
forecast:
    lea edx, [esp+4+0x10]
    mov eax, [esp+4+0x34]
    jmp occupants
breakdown:
    lea edx, [esp+4+0x98]
    mov eax, [esp+4+0xfc]
occupants:
    push ebx
    push esi
    push edi
    push ebp
    push ecx
    mov ebx, edx
    mov ebp, eax
    lea esi, [ecx+0x54+0x10]   # town army, first slot
    mov edi, 7
1:  mov ecx, [esi]
    test ecx, ecx
    jz 2f
    add ecx, 8
    mov edx, [ecx]
    call [edx+0x40]           # counted troops in this slot
    test eax, eax
    jz 2f
    mov ecx, [esi]
    mov eax, [ecx]
    push ebx
    push ebp
    call [eax+0x60]           # same virtual income method as field armies
2:  add esi, 4
    dec edi
    jnz 1b
    pop ecx
    pop ebp
    pop edi
    pop esi
    pop ebx
    game jmp, 0x89a2b0              # original building yield, exactly once

# Fixed screens have the original class's size. Only center the selected
# mode, since the player can still switch to an unmodified resolution.
center:
    mov eax, [0xad2508]
    cmp eax, [active_width]
    jne 1f
    mov edx, [0xad250c]
    sub eax, [skin_width]
    sub edx, [skin_height]
    shr eax, 1
    shr edx, 1
    ret
1:  xor eax, eax
    xor edx, edx
    ret

.global menu_picture, town_picture, battlefield, town_size
menu_picture:
    call center
    add [esp+8], eax
    add [esp+12], edx
    game jmp, 0x599ea0

town_picture:
    call center
    add [esp+8], eax           # y already comes from Town_Image
    game jmp, 0x597e50

battlefield:
    call center
    add [esp+4], eax
    add [esp+8], edx
    game jmp, 0x5a6500

# Only town picture scale calculations should see the original width.
town_size:
    push dword ptr [esp+4]
    game call, 0x8d2e20
    add esp, 4
    mov edx, [0xad2508]
    cmp edx, [active_width]
    jne 1f
    mov edx, [eax]
    add edx, [skin_width]
    mov [eax+8], edx
    mov edx, [eax+4]
    add edx, [skin_height]
    mov [eax+12], edx
1:  ret

# The mage guild compares its screen width with 1024. Preserve flags
# for its two branches (< for 800, == for 1024, > for 1280).
.global guild_class, small_view
guild_class:
    cmp esi, [active_width]
    jne 1f
    cmp dword ptr [skin_width], 1024
    ret
1:  cmp esi, 1024
    ret

# In the smallest class the original adventure view assumes no padding.
small_view:
    call center
    mov [esi+0xcc], eax
    mov [esi+0xd0], edx
    ret

# Optional older DirectDraw API. The game passes (null, output, IID, null).
# Preserve its stdcall boundary around the freestanding C++ helper.
.global legacy_display
legacy_display:
    push dword ptr [esp+12]
    push dword ptr [esp+12]
    push dword ptr [0x970018]
    call h4_draw4
    add esp, 12
    ret 16

# The stock startup code calls CreateSurface even after DirectDraw creation
# fails. It also asks a missing primary surface for its pixel format. Follow
# the same exit as a failed game window before either dereference.
.global startup_display
startup_display:
    cmp dword ptr [0xad2544], 0
    jz 1f
    game call, 0x8d2c20
    cmp dword ptr [0xad2548], 0
    jz 1f
    game jmp, 0x8d281e
1:  game jmp, 0x8d2954

# A display may expose no stock 16-bit resolution. In that case the
# first DIB would be created with all three color masks unset. Honor
# the enumerated format when present, otherwise initialize RGB565.
.global initial_surface
initial_surface:
    cmp dword ptr [0xaaf10c], 0
    jne 1f
    push 0x001f
    push 0x07e0
    push 0xf800
    game call, 0x63be00
    add esp, 12
1:  game jmp, 0x8d98a0

# Load the local data pack first, then process the game's optional new.h4r
# and all expansion archives in their original order.
.global overlay
overlay:
    push offset resource_name
    game call, 0x7ff910
    add esp, 4
    game jmp, 0x7ff910
