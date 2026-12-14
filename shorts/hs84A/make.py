import json,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
W,H=1080,1920
BLACK='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
BOLD='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
MED='/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc'
F=lambda p,s:ImageFont.truetype(p,s,index=1)  # index 1 = KR
GREEN=(47,107,79); INK=(31,35,38)
cfg=json.load(open('scenes.json')); only=[int(x) for x in sys.argv[1:]]
Path('build/ov').mkdir(parents=True,exist_ok=True); Path('build/sc').mkdir(exist_ok=True)

def pill(d,cx,y,text,font,fg,bg,padx=30,pady=16,r=None,outline=None):
    tw=d.textlength(text,font=font); a,dsc=font.getmetrics(); h=a+dsc
    box=[cx-tw/2-padx,y,cx+tw/2+padx,y+h+pady*2]
    d.rounded_rectangle(box,r if r is not None else (h+pady*2)//2,fill=bg,outline=outline,width=4 if outline else 0)
    d.text((cx,y+pady),text,font=font,fill=fg,anchor='ma'); return box[3]

def wrap(d,text,font,maxw):
    out=[]
    for para in text.split('\n'):
        cur=''
        for w in para.split(' '):
            t=(cur+' '+w).strip()
            if d.textlength(t,font=font)<=maxw or not cur: cur=t
            else: out.append(cur); cur=w
        out.append(cur)
    return out

def overlay(s,i,last):
    im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
    # 상단 고정 칩
    pill(d,W//2,70,'힐스테이트 운정  ·  84A 타입  ·  34평',F(BOLD,34),(255,255,255),(*INK,215),padx=28,pady=12)
    if i==0:
        y=230
        for ln in s['head'].split('\n'):
            d.text((W//2,y),ln,font=F(BLACK,120),fill=GREEN if '84A' in ln else INK,anchor='ma',stroke_width=8,stroke_fill=(255,255,255)); y+=150
        pill(d,W//2,y+20,s['sub'],F(BOLD,46),(255,255,255),GREEN,padx=34)
    elif s.get('end'):
        bx=[90,470,W-90,990]; d.rounded_rectangle(bx,36,fill=(255,255,255,235),outline=GREEN,width=6)
        d.text((W//2,520),'매물 · 가격 문의',font=F(BOLD,54),fill=GREEN,anchor='ma')
        d.text((W//2,630),'현대베스트부동산',font=F(BLACK,92),fill=INK,anchor='ma')
        d.text((W//2,780),'031-949-6649',font=F(BLACK,110),fill=GREEN,anchor='ma')
    else:
        y=pill(d,W//2,175,s['head'],F(BLACK,78),(255,255,255),GREEN,padx=40,pady=14,r=26)
        if s.get('sub'): pill(d,W//2,y+18,s['sub'],F(BOLD,44),INK,(255,255,255,235),padx=30,pady=10)
    # 자막
    cap=s.get('caption',s['narration'])
    f=F(BOLD,58); lines=wrap(d,cap,f,W-160); lh=80
    y0=1170-len(lines)*lh//2
    d.rounded_rectangle([50,y0-26,W-50,y0+len(lines)*lh+14],28,fill=(0,0,0,150))
    for k,ln in enumerate(lines):
        d.text((W//2,y0+k*lh),ln,font=f,fill=(255,255,255),anchor='ma',stroke_width=3,stroke_fill=(0,0,0))
    # 하단 정보 띠 (쇼츠 하단 UI 위)
    d.rectangle([0,H-600,W,H-470],fill=(0,0,0,170))
    d.text((W//2,H-585),'현대베스트부동산  031-949-6649',font=F(BOLD,42),fill='white',anchor='ma')
    d.text((W//2,H-522),'3D 평면은 도면을 바탕으로 만든 모형이며 실제와 다를 수 있습니다',font=F(MED,28),fill=(225,225,225),anchor='ma')
    p=f'build/ov/{i+1:02d}.png'; im.save(p); return p

parts=[]
for i,s in enumerate(cfg['scenes']):
    out=f'build/sc/{i+1:02d}.mp4'; parts.append(out)
    if only and i+1 not in only: continue
    ov=overlay(s,i,i==len(cfg['scenes'])-1)
    dur=s['dur']
    vf=f"[0:v]fps=30,scale={W}:{H},format=rgba[bg];[bg][1:v]overlay=0:0,format=yuv420p"
    if i>0: vf+=",fade=t=in:st=0:d=0.2"
    if i==len(cfg['scenes'])-1: vf+=f",fade=t=out:st={dur-0.5:.2f}:d=0.5"
    vf+="[v];[2:a]adelay=150|150,apad,atrim=0:%.3f[a]"%dur
    subprocess.run(['ffmpeg','-y','-v','error','-framerate','15','-i',f'build/frames/s{i+1:02d}_%04d.jpg','-i',ov,'-i',s['audio'],
      '-filter_complex',vf,'-map','[v]','-map','[a]','-t',f'{dur:.3f}','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-r','30',
      '-c:a','aac','-b:a','160k','-ar','44100','-ac','2',out],check=True)
    print('scene',i+1,'ok')
Path('build/list.txt').write_text(''.join(f"file '{Path(p).resolve()}'\n" for p in parts))
subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i','build/list.txt','-c','copy','-movflags','+faststart','힐스테이트운정_84A_쇼츠.mp4'],check=True)
print('done')
