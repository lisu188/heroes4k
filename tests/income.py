"""Town and field income fixtures with real forecast, payment and difficulty code."""

from .x86 import asm

# Supply one town, a field army, and one separate garrison. The fixture
# provides owner lookup, intrinsic stats and item enumeration. The game
# runs the Bag, Estates, Peasant, hall, treasury and difficulty calculations.
goldranges = [
    (0x418B90, 0x418BC1),
    (0x44C930, 0x44C964),
    (0x46B000, 0x46B012),
    (0x63DA80, 0x63DA9C),
    (0x63DC00, 0x63DC07),
    (0x63E2C0, 0x63E39F),
    (0x640220, 0x6402AA),
    (0x651070, 0x65116E),
    (0x6555A0, 0x6555E8),
    (0x655F7A, 0x655F8F),
    (0x7E10F0, 0x7E1253),
    (0x7E3B90, 0x7E3CEA),
    (0x7E3DD0, 0x7E3DFF),
    (0x899D50, 0x899D69),
    (0x899D69, asm("pop edi\npop esi\npop ebx\nadd esp,0x68\nret")),
    (0x89A0FA, 0x89A186),
    (0x89A2B0, 0x89A2E7),
    (0x984624, 0x984770),
]
gsetup = """
.equ PLAYER,0xd20000
.equ TOWN,0xd30000
.equ STACK,0xd40000
.equ ARMY,0xd50000
.equ OUTPOST,0xd60000
.equ EMPTY,0xd70000
.equ GAMEDATA,0xd80000
.equ OBJFUN,0xd90000
.equ RESULT,0xdb0000
mov byte ptr [0xab5ff1],1
mov dword ptr [PLAYER+0x2bc],0xd21000
mov dword ptr [0xd21010],0xd22000
mov dword ptr [0xd21014],0xd22004
mov dword ptr [0xd22000],TOWN
mov dword ptr [PLAYER+0x68],0xd23000
mov dword ptr [0xd23010],0xd24000
mov dword ptr [0xd23014],0xd24004
mov dword ptr [0xd24000],ARMY+0xc
mov dword ptr [PLAYER+0x188],0xd25000
mov dword ptr [0xd25000],0xd25010
mov dword ptr [0xd25010],0xd25000
mov dword ptr [0xd25018],OUTPOST
mov dword ptr [STACK],0x98469c
mov dword ptr [STACK+8],0x984624
mov dword ptr [EMPTY],0x98469c
mov dword ptr [EMPTY+8],0x984624
mov dword ptr [TOWN+0x40],0xd91000
mov dword ptr [TOWN+0x58],0xd91020
mov dword ptr [0xd91008],0x168
mov dword ptr [0xd91024],0x150
mov dword ptr [TOWN+0x1a8],OBJFUN
mov dword ptr [OBJFUN+0x1c],offset gameobj
mov dword ptr [OBJFUN+0x24],offset owner
mov dword ptr [OBJFUN+0x38],offset owner
mov dword ptr [GAMEDATA+0x640],0xd81000
mov dword ptr [0xd81000],PLAYER+4
mov eax,EMPTY
mov ecx,7
mov edi,TOWN+0x64
rep stosd
mov ecx,7
mov edi,ARMY+0x84
rep stosd
mov ecx,7
mov edi,OUTPOST+0x64
rep stosd
jmp fixtures
gameobj:
 mov eax,GAMEDATA
 ret
owner:
 xor eax,eax
 ret
payout:
 sub esp,0x68
 push ebx
 push esi
 push edi
 mov esi,TOWN
 mov edi,TOWN+0xa4
 jmp 0x89a0fa
fixtures:
"""

where = ("TOWN+0x64", "ARMY+0x84", "OUTPOST+0x64")
minranges = [
    (0x725690, 0x7256F9),
    (0x54E5A0, 0x54E5A7),
    (0x72D6F0, 0x72D866),
    (0x989028, 0x989420),
    (0x731910, 0x731917),
]

estate_ranges = (
    goldranges
    + minranges
    + [
        (0x467ED0, 0x467ED6),
        (0x72A1F0, asm("mov eax,100\nret")),
        (0x72A260, asm("mov eax,18\nret")),
        (0x72DA20, 0x72DAA0),
        (0x72DAA0, asm("pop ebp\npop edi\npop esi\npop ebx\nadd esp,0x1c\nret 16")),
        (0x7E3E00, 0x7E3E36),
    ]
)
bagranges = estate_ranges + [
    (0x549A60, 0x549A6F),
    (0x54A9D0, 0x54AA1A),
    (0x65EA20, 0x65EA50),
    (0x659DC6, 0x659DD3),
    (0x659DD3, b"\xc3"),
    (0x725660, 0x725689),
    (0x731C20, asm("mov ecx,0xd11000\njmp 0x54a9d0", 0x731C20)),
    (0x97B4D4, 0x97B4F0),
    (0x988C3C, 0x988C7C),
]
bagsetup = gsetup + """
 xor ebp,ebp
 mov eax,0xd12000
 call 0x659dc6
 mov [0xd13000],eax
 mov dword ptr [0xd11024],0xd13000
 """

bonusranges = bagranges + [
    (0x4D8A30, 0x4D8BF6),
    (0x4D8BF6, b"\xc3"),
    (0x8E0164, 0x8E018B),
    (0x970A90, 0x970A98),
    (0x978E28, 0x978E30),
    (0x979ACC, 0x979AE0),
    (0x979B60, 0x979B68),
]
fullincsetup = bagsetup + """
 mov dword ptr [ARMY+0x78],0xd91020
 mov dword ptr [ARMY+0x1c8],OBJFUN
 mov dword ptr [OUTPOST+0x58],0xd91020
 mov dword ptr [OUTPOST+0x1a8],OBJFUN
"""

RANGES = bonusranges + [(0x830F40, 0x830F56), (0x7E14D9, 0x7E150E), (0x7E150E, b"\xc3")]


def earnings(place, setting, computer, slot=0, peasants=0, hero=True):
    unit = f"{place}+{slot*4}"
    farmers = f"{place}+{((slot+1)%7)*4}"
    return f"""
 mov dword ptr [GAMEDATA+0xec],3
 mov dword ptr [GAMEDATA+0x64c],{setting}
 mov dword ptr [GAMEDATA+0x644],0xd81008
 mov dword ptr [0xd81004],0xdc0004
 mov dword ptr [0xdc02b8],1
 mov dword ptr [PLAYER+0x2b8],0
 mov byte ptr [PLAYER+0x88],{computer}
 mov dword ptr [0xd11028],0xd13004
 mov dword ptr [TOWN+0xa4],1
 mov dword ptr [PLAYER+0xc8],0
 mov dword ptr [0xd10000],0x989310
 mov dword ptr [0xd10008],0x989298
 mov dword ptr [0xd106a0],5
 mov dword ptr [0xd10738],1
 mov dword ptr [0xd1073c],-1
 mov dword ptr [{unit}],{'0xd10000' if hero else 'EMPTY'}
 mov dword ptr [STACK+0x9c],47
 mov dword ptr [STACK+0xa0],{peasants}
 mov dword ptr [{0xab1f30+47*0xe0+0x5c}],14
 mov dword ptr [{farmers}],{'STACK' if peasants else 'EMPTY'}
 mov ecx,PLAYER
 push 3
 push RESULT
 call 0x7e10f0
 mov eax,[RESULT]
 call put

 # Run the separate town subtotal loop without opening a window.
 pushad
 sub esp,0x108
 mov dword ptr [esp+0xf8],3
 lea edi,[esp+0x94]
 xor eax,eax
 mov ecx,7
 rep stosd
 mov ebx,PLAYER
 call 0x7e14d9
 mov eax,[esp+0x94]
 call put
 add esp,0x108
 popad

 mov ecx,TOWN
 call 0x899d50
 call payout
 mov ecx,ARMY+0x74
 push 0
 call 0x640220
 mov ecx,OUTPOST+0x54
 push 0
 call 0x640220
 mov eax,[PLAYER+0xc8]
 call put
 push PLAYER
 push 0
 call 0x830f40
 movzx eax,al
 call put

 pushad
 sub esp,0x70
 mov dword ptr [esp+0x24],GAMEDATA
 mov dword ptr [esp+0x34],0xdf0000
 mov dword ptr [esp+0x38],0xdf0002
 mov ebx,GAMEDATA
 xor esi,esi
 call 0x4d8a30
 add esp,0x70
 popad
 mov eax,[PLAYER+0xc8]
 call put
 mov dword ptr [{unit}],EMPTY
 mov dword ptr [{farmers}],EMPTY
 """
