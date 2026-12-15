from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import zstandard as zstd,hashlib,json
src=Path('GG（103个）'); out=Path('prepared/extra-banks'); out.mkdir(parents=True,exist_ok=True)
groups=[['S 索尼克1','S 索尼克3','C 超级忍1','C 超级忍2','T 塔尔斯大冒险','Z 真宝珠小子'],['N 怒之铁拳2','A 阿拉丁','S 狮子王','T 唐老鸭2','X 吸血鬼复苏','R 忍者龙剑传'],['S 索尼克赛车2','C 吃豆小精灵','K 口袋台球','C 仓库番','S 侍魂','E 饿狼传说特别版']]
base=Path('tools/Gamp/Set/Common'); font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17); tiny=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',12)
limits=[45535,6220,149556,33966]; padding=524288; manifest=[]
for i,games in enumerate(groups,1):
 if i == 1: continue
 romout=bytearray(padding*6)
 for j,title in enumerate(games):
  f=src/(title+'.gg'); data=f.read_bytes(); compressed=zstd.ZstdCompressor(level=9).compress(data)
  if len(compressed)>padding or zstd.ZstdDecompressor().decompress(compressed)!=data: raise ValueError(title)
  romout[j*padding:j*padding+len(compressed)]=compressed
  manifest.append({'group':i,'slot':j+1,'name':title,'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'compressed':len(compressed)})
 (out/f'ROM0{i}').write_bytes(romout)
 imgs=[Image.open(base/f'{n:02}.png').convert('RGB') for n in range(1,5)]
 draw=ImageDraw.Draw(imgs[0]);
 for j,title in enumerate(games):
  label={'S 索尼克3':'索尼克混沌','Z 真宝珠小子':'祖尔魔灵'}.get(title,title.split(' ',1)[-1]); box=draw.textbbox((0,0),label,font=font); x=(240-(box[2]-box[0]))//2; y=155+28*j; draw.text((x+1,y+1),label,font=font,fill='black'); draw.text((x,y),label,font=font,fill='white')
 draw.text((87,324),'设置',font=font,fill='white')
 for j,title in enumerate(games):
  art=Image.open(src/(title+'.png')).convert('RGB'); imgs[1].paste(art.resize((12,60)),(1+22*j,1)); imgs[3].paste(art.resize((51,58)),(2+59*j,2))
 draw=ImageDraw.Draw(imgs[2]);
 for col in range(6):
  for row,bank in enumerate(groups):
   label={'S 索尼克3':'索尼克混沌','Z 真宝珠小子':'祖尔魔灵'}.get(bank[col],bank[col].split(' ',1)[-1]); draw.text((29+col*240,15+16*row),label,font=tiny,fill='white' if row==i-1 else '#b4b4b4')
 full=b''
 for n,(im,limit) in enumerate(zip(imgs,limits),1):
  import io
  stream=io.BytesIO(); im.quantize(colors=128,method=Image.Quantize.MEDIANCUT).save(stream,format='PNG',optimize=True); b=stream.getvalue()
  if len(b)>limit: raise ValueError(f'group {i} image {n}: {len(b)} > {limit}')
  full+=b+bytes(limit-len(b)); print('group',i,'image',n,len(b),'/',limit)
 (out/f'IMG0{i}').write_bytes(full)
(out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print('games',len(manifest))
