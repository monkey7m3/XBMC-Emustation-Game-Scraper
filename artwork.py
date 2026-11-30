# Portable bounded PNG to baseline JPEG converter, Python 2.7/3.
import struct,zlib,math,os
PNG=b'\x89PNG\r\n\x1a\n'
def pack(*v): return struct.pack('B'*len(v),*v)
def u16(n): return struct.pack('>H',n)
def paeth(a,b,c):
 p=a+b-c; x=abs(p-a); y=abs(p-b); z=abs(p-c)
 return a if x<=y and x<=z else b if y<=z else c

def decode(path,cancel):
 with open(path,'rb') as f:
  if f.read(8)!=PNG: raise ValueError('Not PNG')
  chunks=[]; palette=None; alpha=[]; total=0; w=h=0
  while True:
   cancel(); header=f.read(8)
   if len(header)!=8: raise ValueError('Truncated PNG')
   n,t=struct.unpack('>I4s',header); total+=n
   if total>8*1024*1024: raise ValueError('PNG too large')
   data=f.read(n); crc=f.read(4)
   if len(data)!=n or len(crc)!=4 or (zlib.crc32(t+data)&0xffffffff)!=struct.unpack('>I',crc)[0]: raise ValueError('PNG CRC error')
   if t==b'IHDR':
    w,h,depth,kind,comp,flt,inter=struct.unpack('>IIBBBBB',data)
    if not w or not h or w*h>2000000 or max(w,h)>2048 or inter or comp or flt or depth not in (1,2,4,8) or (kind not in (0,3) and depth!=8): raise ValueError('Unsupported PNG dimensions/depth/interlace')
   elif t==b'PLTE': palette=bytearray(data)
   elif t==b'tRNS': alpha=bytearray(data)
   elif t==b'IDAT': chunks.append(data)
   elif t==b'IEND': break
  channels={0:1,2:3,3:1,4:2,6:4}[kind]; stride=(w*channels*depth+7)//8; bpp=max(1,(channels*depth+7)//8)
  limit=(stride+1)*h; dec=zlib.decompressobj(); raw=dec.decompress(b''.join(chunks),limit+1)
  if len(raw)!=limit or dec.unconsumed_tail: raise ValueError('Invalid PNG data size')
  raw=bytearray(raw); del chunks
  scale=max(1.0,max(w,h)/384.0); ow=max(1,int(w/scale)); oh=max(1,int(h/scale)); out=bytearray(); prev=bytearray(stride); target=0
  for y in range(h):
   if y%16==0: cancel()
   pos=y*(stride+1); mode=raw[pos]; row=raw[pos+1:pos+1+stride]
   if mode>4: raise ValueError('Invalid PNG filter')
   if mode:
    for i in range(stride):
     a=row[i-bpp] if i>=bpp else 0; b=prev[i]; c=prev[i-bpp] if i>=bpp else 0
     row[i]=(row[i]+(a if mode==1 else b if mode==2 else (a+b)//2 if mode==3 else paeth(a,b,c)))&255
   prev=row
   if target>=oh or y!=int(target*h/float(oh)): continue
   target+=1
   for x in range(ow):
    j=int(x*w/float(ow)); a=255
    if kind in (0,3):
     v=(row[j*depth//8]>>(8-depth-(j*depth%8)))&((1<<depth)-1)
     if kind==3:
      r,g,b=palette[v*3:v*3+3]; a=alpha[v] if v<len(alpha) else 255
     else: r=g=b=v*255//((1<<depth)-1)
    else:
     vals=row[j*channels:j*channels+channels]
     if kind==4: r=g=b=vals[0]; a=vals[1]
     else: r,g,b=vals[:3]; a=vals[3] if kind==6 else 255
    out.extend(((r*a+255*(255-a))//255,(g*a+255*(255-a))//255,(b*a+255*(255-a))//255))
  return ow,oh,out

# Standard zigzag starts 0,1,8,16,9,2.
ZZ=sorted(range(64),key=lambda i:(i//8+i%8, i//8 if (i//8+i%8)%2 else -(i//8)))
C=[[math.cos((2*x+1)*u*math.pi/16)*(0.353553390593 if u==0 else 0.5) for x in range(8)] for u in range(8)]
Q=[max(8, min(90, 10+3*(i//8+i%8))) for i in range(64)]
AC=[0,240]+[r*16+s for r in range(16) for s in range(1,11)]; ACMAP=dict((v,i) for i,v in enumerate(AC))
def encode(path,w,h,rgb,cancel):
 with open(path,'wb') as f:
  def seg(t,b): f.write(pack(255,t)+u16(len(b)+2)+b)
  f.write(b'\xff\xd8'); seg(219,pack(0,*[Q[i] for i in ZZ])); seg(192,pack(8)+u16(h)+u16(w)+pack(3,1,17,0,2,17,0,3,17,0))
  seg(196,pack(0)+pack(*([0]*3+[12]+[0]*12))+pack(*range(12))+pack(16)+pack(*([0]*7+[len(AC)]+[0]*8))+pack(*AC))
  seg(218,pack(3,1,0,2,0,3,0,0,63,0)); bits=[0,0]; last=[0,0,0]
  def emit(v,n):
   bits[0]=(bits[0]<<n)|v; bits[1]+=n
   while bits[1]>=8:
    bits[1]-=8; b=(bits[0]>>bits[1])&255; f.write(pack(b));
    if b==255: f.write(b'\x00')
   bits[0]&=(1<<bits[1])-1
  def mag(v):
   n=abs(v).bit_length(); return n,v if v>=0 else v+(1<<n)-1
  for y in range(0,h,8):
   cancel()
   for x in range(0,w,8):
    planes=[[],[],[]]
    for j in range(8):
     for i in range(8):
      p=(min(y+j,h-1)*w+min(x+i,w-1))*3; r,g,b=rgb[p:p+3]
      planes[0].append(.299*r+.587*g+.114*b-128); planes[1].append(-.168736*r-.331264*g+.5*b); planes[2].append(.5*r-.418688*g-.081312*b)
    for k,a in enumerate(planes):
     tmp=[sum(a[j*8+i]*C[u][i] for i in range(8)) for j in range(8) for u in range(8)]
     coeff=[int(round(sum(tmp[j*8+u]*C[v][j] for j in range(8))/Q[v*8+u])) for v in range(8) for u in range(8)]
     d=coeff[0]-last[k]; last[k]=coeff[0]; n,v=mag(d); emit(n,4); emit(v,n); run=0
     for idx in ZZ[1:]:
      d=coeff[idx]
      if not d: run+=1; continue
      while run>=16: emit(ACMAP[240],8); run-=16
      n,v=mag(d); emit(ACMAP[run*16+n],8); emit(v,n); run=0
     if run: emit(0,8)
  if bits[1]: emit((1<<(8-bits[1]))-1,8-bits[1])
  f.write(b'\xff\xd9')
def convert(src,dst,cancel):
 # Prefer native Pillow if installed, otherwise portable codec.
 try: from PIL import Image
 except ImportError: Image=None
 if Image:
  im=Image.open(src)
  try:
   if im.size[0]*im.size[1]>2000000 or max(im.size)>2048: raise ValueError('Image dimensions exceed limit')
   im.thumbnail((384,384)); im.convert('RGB').save(dst,'JPEG',quality=85)
  finally: im.close()
 else:
  w,h,rgb=decode(src,cancel); encode(dst,w,h,rgb,cancel)
