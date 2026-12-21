"""Bancho battles (Discs 2-5): the 128x128 4-bit sheet at VRAM (960,256)
(pictures/pictures.json pic-90ba6bd583). Redraws in English, in the same
slots: the command items (48x12 each: 攻撃 魔術 / 究極奥義 奥義), the magic
menu's spell names (6 rows x 2 columns of 48x12, same names as the battle
module's strings), 防御 / 逃げ (32x12) in the font_en letters at 6 px pitch,
index 1 with an index-2 shadow at (+1,+1) like the Japanese glyphs; the small
window headers (レベル アイテム ネーム コマンド マジック ターゲット) in a 3x5 capital
font, index 6 with an index-1 shadow. Digits, hand cursors, arrows, MP, HP
NUM, DEV, the roman numerals are kept.

usage: py tools/art/battle_sheet.py <exported original.png> <out.png>
(export: py tools/pictures.py export <Disc 2.bin> <battle save state> s277029:512 <out.png>)
"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); import font_en
from PIL import Image
import numpy as np
src,dst=sys.argv[1],sys.argv[2]
im=Image.open(src); a=np.array(im)
SMALL={  # 3x5 caps, '#'=ink
'A':["###","#.#","###","#.#","#.#"],'C':["###","#..","#..","#..","###"],'D':["##.","#.#","#.#","#.#","##."],
'E':["###","#..","##.","#..","###"],'G':["###","#..","#.#","#.#","###"],'I':["###",".#.",".#.",".#.","###"],
'L':["#..","#..","#..","#..","###"],'M':["#.#","###","###","#.#","#.#"],'N':["##.","#.#","#.#","#.#","#.#"],
'O':["###","#.#","#.#","#.#","###"],'R':["##.","#.#","##.","#.#","#.#"],'T':["###",".#.",".#.",".#.",".#."],
'V':["#.#","#.#","#.#","#.#",".#."],' ':["...","...","...","...","..."]}
def clear(x0,y0,x1,y1): a[y0:y1,x0:x1]=0
def put(x,y,ink,shadow):
    if 0<=x<128 and 0<=y<128: a[y,x]=ink
def draw_big(text,x0,y0,x1,ink=1,shadow=2,center=True):
    w=6*len(text)-1
    x=x0+max(0,((x1-x0)-w)//2) if center else x0+1
    pts=[]
    for i,ch in enumerate(text):
        for r,bits in enumerate(font_en.rows(ch)):
            for c in range(font_en.W):
                if bits>>(font_en.W-1-c)&1: pts.append((x+6*i+c,y0+r))
    S=set(pts)
    for (px,py) in pts:
        q=(px+1,py+1)
        if q not in S and q[0]<x1 and q[1]<y0+12: a[q[1],q[0]]=shadow
    for (px,py) in pts:
        assert px<x1, (text,px,x1)
        a[py,px]=ink
def draw_small(text,x0,y0,ink=6,shadow=1):
    pts=[]
    for i,ch in enumerate(text):
        for r,row in enumerate(SMALL[ch]):
            for c,v in enumerate(row):
                if v=='#': pts.append((x0+4*i+c,y0+r))
    S=set(pts)
    for (px,py) in pts:
        q=(px+1,py+1)
        if q not in S: a[q[1],q[0]]=shadow
    for (px,py) in pts:
        assert px<128; a[py,px]=ink
# command items (48 px each), ultimate / secret moves
clear(0,32,96,56)
draw_big("Attack",0,32,48); draw_big("Magic",48,32,96)
draw_big("Ultimate",0,44,48); draw_big("Secret",48,44,96)
# spell grid: 6 rows x 2 columns of 48x12
L=["Cure","Curero","Curego","Fire","Firero","Firego"]
R=["Blizza","Blizzaro","Blizzago","Thunda","Thundaro","Thundago"]
for i in range(6):
    y=56+12*i; clear(0,y,96,y+12)
    draw_big(L[i],0,y,48,center=False); draw_big(R[i],48,y,96,center=False)
# guard / run (right column, 12 px rows)
clear(96,72,128,96)
draw_big("Guard",96,72,128,center=False); draw_big("Run",96,84,128,center=False)
# small headers (right column)
clear(96,10,114,16); draw_small("LV",97,10)
clear(104,16,128,24); draw_small("ITEM",106,17)
clear(96,24,128,32); draw_small("NAME",105,25)
clear(96,40,128,48); draw_small("COMMAND",97,42)
clear(96,48,128,56); draw_small("MAGIC",97,49)
clear(96,56,128,64); draw_small("TARGET",97,57)
out=Image.fromarray(a,"P"); out.putpalette(im.getpalette()); out.save(dst)
print("ok")
