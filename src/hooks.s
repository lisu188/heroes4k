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

# These mid-function calls must preserve all registers except the
# one that receives the decoded action.
.global load_stat
load_stat:
    push eax
    push ecx
    movzx edx, dl
    push 256
    push dword ptr [edi+0x14]
    push edx
    call h4_restore
    add esp, 12
    mov edx, eax
    pop ecx
    pop eax
    ret

.global load_population
load_population:
    push edx
    push ecx
    movzx eax, ax
    push 65536
    push dword ptr [edi+0x10]
    push eax
    call h4_restore
    add esp, 12
    pop ecx
    pop edx
    ret

# The hire site uses EBP and the daily method receives this in ECX.
# The action byte and four-byte counter are four bytes apart.
.global hire
hire:
    push eax
    push ecx
    push edx
    lea eax, [ebp+0x48]
    lea edx, [ebp+0x4c]
    push 1
    push edx
    push eax
    call h4_tavern
    add esp, 12
    pop edx
    pop ecx
    pop eax
    mov byte ptr [esp+4+0xd8], 0x17   # restore caller's unwind state
    ret

.global tavern_day
tavern_day:
    push ecx
    push edx
    lea eax, [ecx+0x48]
    lea edx, [ecx+0x4c]
    push 0
    push edx
    push eax
    call h4_tavern
    add esp, 12
    pop edx
    pop ecx
    xor eax, eax
    ret

.global prison
prison:
    push ecx
    push edx
    push dword ptr [ebp+0xcc]     # allowed mask
    push eax                       # built mask
    call h4_prison
    add esp, 8
    pop edx
    pop ecx
    mov [ebp+0xa4], eax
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
    push ecx
    push edx
    push eax
    lea eax, [ecx+0x54+0x10]   # town army, first slot
    push eax
    call h4_occupants
    add esp, 12
    pop ecx
    game jmp, 0x89a2b0         # original building yield, exactly once

# EDX:EAX is the i386 return pair for y:x. Keep the game's this pointer.
center:
    push ecx
    push offset active_width
    push 0xad2508
    call h4_center
    add esp, 8
    pop ecx
    ret

.global menu_picture, town_picture, battlefield, town_size
menu_picture:
    call center
    add [esp+8], eax
    add [esp+12], edx
    or eax, edx
    jz 1f
    # The original menu only creates its raw picture and buttons. Put the
    # layout's full-size Background behind them on a padded screen.
    push ecx
    mov ecx, [esp+4+16]         # parent window
    push 0x597e50               # construct a bitmap layer window
    push 0x8d98a0               # game allocator
    push 0x58e950               # find a layer by name
    push 0xa54c28               # "background"
    push dword ptr [ecx+0xd4]   # layout used at 0x76dc96, after the reference
    push ecx
    call h4_menu_background
    add esp, 24
    pop ecx
1:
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
    test eax, eax              # result of SetCooperativeLevel
    js 1f
    cmp dword ptr [0xad2544], 0
    jz 1f
    game call, 0x8d2c20
    cmp dword ptr [0xad2548], 0
    jz 1f
    game jmp, 0x8d281e
1:  game jmp, 0x8d2954

# After SetDisplayMode (including the game's 15-bit retry), both the
# window and the new surfaces must use a size the driver accepted.
# The windowed path arrives here after SetCooperativeLevel instead.
.global display_surface, resize_client
display_surface:
    test eax, eax
    jns 1f
    cmp byte ptr [esp+4+0x40], 0
    je 1f
    cmp edi, [active_width]
    jne 1f
    push edi
    push 0xa87760
    push dword ptr [0xad2544]
    call h4_fallback
    add esp, 12
    test eax, eax
    jz 1f
    movzx edi, word ptr [eax]
    movzx ebp, word ptr [eax+2]
    mov [0xad2508], edi
    mov [0xad250c], ebp
1:  game jmp, 0x8d2c20

# The menu and adventure paths both rebuild a zero-origin rectangle
# from their original selection after the display call returns.
resize_client:
    mov eax, [esp+4]
    mov edx, [0xad2508]
    mov [eax+8], edx
    mov edx, [0xad250c]
    mov [eax+12], edx
    game jmp, 0x71eee0

# Windowed surface setup is also called on display changes.
.global window_clipper
window_clipper:
    push dword ptr [0xad2530]
    push dword ptr [0xad2544]
    call h4_clipper
    add esp, 8
    mov [0xad2540], eax
    ret

# DirectDraw passes the same arguments in two different register pairs.
.global startup_format, surface_format
startup_format:
    push ecx
    push esi
    jmp query_format
surface_format:
    push edx
    push eax
query_format:
    call h4_format
    add esp, 8
    ret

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
