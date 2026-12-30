"""Fixture builder for pending map actions, the standalone Tavern and town masks."""

from .x86 import EXIT, asm

# Small in-memory stream implementing the game's Read/Write operations.
stream = (
    """
mov dword ptr [0xd00000],0xd01000
mov dword ptr [0xd01018],offset read_bytes
mov dword ptr [0xd0101c],offset write_bytes
mov dword ptr [0xac3264],0xac3288
mov byte ptr [0xac3268],1
jmp begin
read_bytes:
 push esi
 push edi
 mov esi,[ecx+4]
 mov edi,[esp+12]
 mov ecx,[esp+16]
 mov eax,ecx
 rep movsb
 mov [0xd00004],esi
 pop edi
 pop esi
 ret 8
write_bytes:
 push esi
 push edi
 mov edi,[ecx+4]
 mov esi,[esp+12]
 mov ecx,[esp+16]
 mov eax,ecx
 rep movsb
 mov [0xd00004],edi
 pop edi
 pop esi
 ret 8
bad:
 mov eax,0xdead
 call put
 """
    + EXIT
    + """
begin:
"""
)
NAMES = (0xA7A4A0, 0xA7A3B4, 0xA7A478, 0xA7A38C, 0xA7A470, 0xA7A384)
SCRIPT_RANGES = [
    (0x410C50, 0x410CD0),
    (0x54B5A0, 0x54CB70),
    (0x81C630, 0x81C65E),
    (0x81ED00, 0x81FAAC),
    (0x82D3D0, 0x82D453),
    (0x894420, 0x894469),
    (0x991680, 0x9918B0),
    (0xA7A380, 0xA7A4C4),
]

# Action order is luck, morale, population. Each pair starts with decrease.
VTABLES = (0x991694, 0x991754, 0x99179C, 0x9917E4, 0x991834, 0x991874)
TYPE_IDS = (10, 30, 13, 33, 14, 34)
NAME_LENGTHS = (8, 8, 10, 10, 7, 7)

# The save writer needs space for a single short-lived string.
SCRIPT_RANGES += [(0x8D98A0, asm("mov eax,0xd07000\nret"))]
POPULATION = SCRIPT_RANGES + [(0x8943F0, 0x894411)]
COMBAT = (
    SCRIPT_RANGES
    + [
        (0x822B60, 0x822B8E),
        (0x836CF0, 0x836D34),
        (0x641C90, 0x641CBE),
        (0x651B80, 0x651E0B),
        (0x465E10, 0x465E49),
        (0x654280, 0x654370),
    ]
    + [
        (0x5EB868, 0x5EB894),
        (0x5EB894, b"\xc3"),
        (0x5EDCC0, 0x5EDFBC),
        (0x5EFF50, 0x5F0115),
        (0x6517E0, 0x6517FD),
        (0x6518D0, 0x6518E9),
        (0x652EE0, 0x652F1A),
        (0x98249C, 0x982520),
        (0x984624, 0x984770),
    ]
)
combatpre = """
 .equ fighter,0xd20000
 .equ effecttab,0xd30000
 .equ vbidx,0xd40000
 mov dword ptr [fighter+0x98],0x98249c
 mov dword ptr [fighter+0xa4],0xd06400
 mov dword ptr [0xd06400],0x98469c
 mov dword ptr [0xd06408],0x984624
 mov dword ptr [fighter+0x9c],vbidx
 mov dword ptr [vbidx+8],0x164
 mov dword ptr [fighter+0x200],effecttab
 mov dword ptr [effecttab+8],offset no_effect
 jmp comprebeg
 no_effect:
 xor eax,eax
 ret 4
 comprebeg:
 """


def action(kind, amount, target=1):
    """Read an editor record, apply it, save, restore to a fresh object and apply again."""
    name = NAMES[kind]
    tab = VTABLES[kind]
    sign = 1 if kind % 2 else -1
    population = kind >= 4
    length = NAME_LENGTHS[kind]
    entry = 0xAC3288 + 16 * TYPE_IDS[kind]

    def obj(addr):
        return f"""
    mov dword ptr [{addr}],{tab}
    mov dword ptr [{addr+8}],0
    mov dword ptr [{addr+12}],0
    mov dword ptr [{addr+16}],{sign if population else kind//2}
    mov dword ptr [{addr+20}],{sign}
    """

    def invoke(addr, slot):
        arg = "" if slot == 5 else "push 0"
        return f"""
    mov ecx,{addr}
    mov eax,[ecx]
    {arg}
    push 0xd00000
    call dword ptr [eax+{4*slot}]
    test al,al
    jz bad
    """

    def apply(addr):
        if population:
            return f"""
    mov dword ptr [0xd05024],0xd06000
    mov dword ptr [0xd06130+{4*target}],7000
    mov ecx,{addr}
    mov eax,[ecx]
    push 0
    push 0xd05000
    call dword ptr [eax+40]
    mov ecx,0xd06000
    push {target}
    call 0x8943f0
    call put
    """
        # Two living units in the same army. Test both their bonuses and
        # the value returned for the first one by the combat calculation.
        # Target 2 takes its army from a different event context. Slot 10
        # supplies it at +0x18. Slot 11 supplies the army for target 1.
        method = 40 if target == 2 else 44
        return f"""
    mov dword ptr [0xd06410],0
    mov dword ptr [0xd06414],0
    mov dword ptr [0xd06700],0
    mov dword ptr [0xd06508],0xd06400
    mov dword ptr [0xd06500],0xd08000
    mov dword ptr [0xd06520],0xd08000
    mov dword ptr [0xd06518],0xd08000
    mov dword ptr [0xd08010],0xd06400
    mov dword ptr [0xd08028],0xd0a000
    mov dword ptr [0xd06454],0xd09000
    mov dword ptr [0xd06458],0xd09000
    mov dword ptr [0xd0645c],0xd09028
    mov dword ptr [0xd0a054],0xd0b000
    mov dword ptr [0xd0a058],0xd0b000
    mov dword ptr [0xd0a05c],0xd0b028
    mov dword ptr [0xd0a010],0
    mov dword ptr [0xd0a014],0
    mov ecx,{addr}
    mov eax,[ecx]
    push 0xd06700
    push 0xd06500
    call dword ptr [eax+{method}]
    cmp dword ptr [0xd06458],0xd09014
    jne bad
    cmp dword ptr [0xd0a058],0xd0b014
    jne bad
    mov eax,[0xd06410+{4*(kind//2)}]
    cmp eax,[0xd0a010+{4*(kind//2)}]
    jne bad
    cmp eax,[0xd09004]
    jne bad
    call put
    pushad
    sub esp,0x60
    mov dword ptr [esp+0x50],0
    mov edi,0xd06400
    mov esi,fighter
    xor ebx,ebx
    call 0x5eb868
    add esp,0x60
    mov ecx,fighter{'' if kind>=2 else '+0x98'}
    call {'0x5f0020' if kind>=2 else '0x5eff50'}
    call put
    popad
    """

    return f"""
    mov dword ptr [{entry+4}],{name}
    mov dword ptr [{entry+8}],{length}
    mov dword ptr [0xd02000],{target+amount*256}
    mov dword ptr [0xd00004],0xd02000
    {obj(0xd03000)}
    {invoke(0xd03000,4)}
    mov eax,[0xd0300c]
    call put
    {apply(0xd03000)}
    mov dword ptr [0xd00004],0xd04000
    {invoke(0xd03000,5)}
    mov eax,[0xd00004]
    sub eax,0xd04000
    call put
    movzx eax,word ptr [0xd04000]
    cmp eax,{length}
    jne bad
    mov esi,0xd04002
    mov edi,{name}
    mov ecx,eax
    repe cmpsb
    jne bad
    mov dword ptr [0xd00004],esi
    {obj(0xd03100)}
    {invoke(0xd03100,3)}
    mov eax,[0xd0310c]
    call put
    {apply(0xd03100)}
    """


# Stop at the Prison control's actual enabled and disabled branches.
TOWN = [
    (0x417C10, 0x417E3B),
    (0x418A50, 0x418AAD),
    (0x418B90, 0x418BF5),
    (0x894B10, 0x894B83),
    # Stop once the building mask is stored, before the dwelling population
    # loop asks the game's full creature tables for recruitment rates.
    (0x89A8BB, 0x89A9A0),
    (0x89A9A0, b"\xc3"),
    (0x8B304B, 0x8B3060),
    (0x8B3060, asm("mov eax,1\nret")),
    (0x8B3138, asm("xor eax,eax\nret")),
]


def town(built, allowed, version=8, allowed_hi=0x7FF):
    return f"""
 mov byte ptr [0xd02000],1
 mov dword ptr [0xd02001],{built}
 mov word ptr [0xd02005],0
 mov dword ptr [0xd02007],{allowed}
 mov word ptr [0xd0200b],{allowed_hi}
 mov dword ptr [0xd00004],0xd02000
 mov dword ptr [0xd206d0],0xd10000
 mov ecx,0xd10000
 push 0xd03000
 push {version}
 push 0xd00000
 call 0x417c10
 test al,al
 jz bad
 cmp dword ptr [0xd00004],0xd0200d
 jne bad
 mov eax,[0xd100a4]
 call put
 mov eax,[0xd100cc]
 call put
 mov ebp,0xd20000
 call 0x8b304b
 call put
 pushad
 sub esp,0x40
 mov al,[0xd03000]
 mov [esp+0xd],al
 mov byte ptr [esp+0xe],1
 mov ebp,0xd10000
 call 0x89a8bb
 add esp,0x40
 popad
 mov eax,[0xd100a4]
 call put
 mov eax,[0xd100cc]
 call put
 mov ebp,0xd20000
 call 0x8b304b
 call put
 mov ecx,0xd10000
 push 0
 push 8
 call 0x894b10
 movzx eax,al
 call put
 mov ecx,0xd10000
 push 0
 push 9
 call 0x894b10
 movzx eax,al
 call put
 """


# Exercise the game's object serializer, calendar and availability branch.
TAVERN = [
    (0x470531, 0x47053C),
    (0x47053C, b"\xc3"),
    (0x47063D, 0x47064B),
    (0x47064B, asm("xor eax,eax\nret")),
    (0x470866, asm("mov eax,1\nret")),
    (0x470C61, 0x470C6D),
    (0x470C6D, b"\xc3"),
    (0x470DF0, 0x470E0A),
    (0x470E10, 0x470E81),
    (0x470E90, 0x470F0F),
    (0x977A44, 0x977AF8),
]
tavpre = stream + """
.equ tav,0xd20000
mov dword ptr [tav],0x977a44
mov dword ptr [0xd40600-4],0xd50000
mov dword ptr [0xd40218],0
mov dword ptr [0xd50000],tav
mov dword ptr [0xd50004],-1
jmp start_hires
day:
 mov ecx,0xd40000
 call 0x4d8910
 ret
canhire:
 mov ebp,tav
 push 0
 push 0
 jmp 0x47063d
hire:
 mov ebp,tav
 call 0x470c61
 ret
save_reload:
 mov ecx,tav
 mov eax,[ecx]
 mov dword ptr [0xd00004],0xd30000
 push 0xd00000
 call dword ptr [eax+0xb0]
 cmp dword ptr [0xd00004],0xd30002
 jne bad
 mov esi,tav
 call 0x470531
 mov ecx,tav
 mov eax,[ecx]
 mov dword ptr [0xd00004],0xd30000
 push 0
 push 0
 push 0xd00000
 call dword ptr [eax+0xa8]
 cmp dword ptr [0xd00004],0xd30002
 jne bad
 ret
start_hires:
"""


def tavern(idle, reload):
    return f"""
 mov esi,tav
 call 0x470531
 mov edi,{idle}
 test edi,edi
 jz 2f
 1: call day
 dec edi
 jnz 1b
 2: call canhire
 cmp eax,1
 jne bad
 mov eax,[tav+0x4c]
 call put
 call hire
 call canhire
 test eax,eax
 jnz bad
 mov eax,[tav+0x4c]
 call put
 {'call save_reload' if reload else ''}
 mov eax,[tav+0x4c]
 call put
 call canhire
 test eax,eax
 jnz bad
 xor edi,edi
 3: call day
 inc edi
 cmp edi,10
 ja bad
 call canhire
 test eax,eax
 jz 3b
 mov eax,edi
 call put
 mov eax,[tav+0x4c]
 call put
 """


CALENDAR = TAVERN + [
    (0x40F600, 0x40F601),
    (0x4D8910, 0x4D89E7),
    (
        0x4D89E7,
        asm(
            "pop edi\npop esi\npop ebp\npop ebx\nadd esp,0x50\npop eax\nmov fs:[0],eax\nadd esp,8\nret"
        ),
    ),
    (0x4D8C50, b"\xc3"),
]
