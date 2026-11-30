# -*- coding: utf-8 -*-
# Emustation ScreenScraper experimental client; Python 2.7 / 3 compatible.
from __future__ import print_function
import os, sys, re, time, hashlib, zlib, json, zipfile, traceback
try:
    from urllib import urlencode
    from urllib2 import urlopen, Request, HTTPError
    from urlparse import urlsplit
except ImportError:
    from urllib.parse import urlencode, urlsplit
    from urllib.request import urlopen, Request
    from urllib.error import HTTPError
import ssl
import gc
import struct
import artwork
from providers import Public, MAP
import xml.etree.ElementTree as ET
try:
    unicode
except NameError:
    unicode = str
try:
    import xbmc, xbmcgui
except ImportError:
    xbmc = xbmcgui = None
BASE = 'https://api.screenscraper.fr/api2/'
SYSTEMS = {'nes':3,'famicom':3,'snes':4,'sfc':4,'n64':14,'gb':9,'gbc':10,'gba':12,'megadrive':1,'genesis':1,'mastersystem':2,'gamegear':21,'sg1000':109,'32x':19,'sega32x':19,'segacd':20,'psx':57,'pcengine':31,'tg16':31,'atari2600':26,'atari5200':40,'atari7800':41,'atarilynx':28,'lynx':28,'colecovision':48,'wonderswan':45,'wonderswancolor':46,'ngp':25,'ngpc':82,'virtualboy':11,'fds':106}
ALIASES = {'genesis':'megadrive','famicom':'nes','tg16':'pcengine'}
MEDIA = [('boxart','box-2D'),('boxart3d','box-3D'),('screenshots','ss'),('logo','wheel'),('mix','mixrbv1'),('videos','video')]
DEFAULT = dict(fallback_artwork=True,fallback_metadata=True,convert_png=False,batch_size='10',pause_seconds='1',min_free_mb='8',provider='libretro',fallback=True,titleart=False,user='',password='',devid='',devpassword='',region='us',language='en',matching='hash',overwrite=False,metadata=True,boxart=True,boxart3d=False,screenshots=True,logo=True,mix=False,videos=False)
EXT = set('zip 7z nes fds unf unif smc sfc fig swc n64 z64 v64 gb gbc gba md gen smd bin sms gg sg 32x cue ccd chd iso pce a26 a52 a78 lnx col rom ws wsc ngp ngc vb'.split())
DISC = set(['cue','ccd','chd','iso'])
class Stop(Exception): pass
class APIError(Exception): pass
class Missing(Exception): pass

def mkdir(p):
    if not os.path.isdir(p): os.makedirs(p)
def read(p):
    with open(p,'rb') as f: return f.read()
def write(p,data):
    mkdir(os.path.dirname(p))
    # Short temporary name avoids FATX 42-character limit.
    tmp=os.path.join(os.path.dirname(p),'ss_%s.tmp'%hashlib.md5(p.encode('utf-8')).hexdigest()[:12])
    with open(tmp,'wb') as f: f.write(data)
    if os.path.exists(p): os.remove(p)
    os.rename(tmp,p)
def clean(v):
    if v is None: return ''
    if isinstance(v,dict): v=v.get('text','')
    return unicode(v).replace('\r',' ').replace('\n',' ').replace('&',' and ').replace('<','').replace('>','')
def pick(items,key,value):
    if not isinstance(items,list): return ''
    for item in items:
        if item.get(key)==value: return clean(item)
    for item in items:
        if item.get(key) in ('wor','us','en','eu'): return clean(item)
    return clean(items[0]) if items else ''
def norm(s):
    s=re.sub(r'\([^)]*\)|\[[^]]*\]',' ',s.lower())
    return re.sub(r'[^a-z0-9]','',s)
def synopsis(g,filename,c):
    lang=c['language']; region=c['region']
    genres=[pick(x.get('noms',[]),'langue',lang) for x in g.get('genres',[])]
    fields=[('Name',pick(g.get('noms',[]),'region',region) or os.path.splitext(filename)[0]),('Filename',filename),('Release Year',pick(g.get('dates',[]),'region',region)[:4]),('Developer',clean(g.get('developpeur'))),('Publisher',clean(g.get('editeur'))),('Genre',', '.join(x for x in genres if x)),('Players',clean(g.get('joueurs'))),('Rating',clean(g.get('note')))]
    desc=pick(g.get('synopsis',[]),'langue',lang)
    return ('\n'.join(k+': '+(v or 'unknown') for k,v in fields)+'\n_________________________\n'+desc+'\n').encode('utf-8')
def media_url(g,kind,region):
    candidates=[m for m in g.get('medias',[]) if m.get('type')==kind and m.get('url','').startswith('https://')]
    for r in (region,'wor','us','eu','jp',''):
        for m in candidates:
            if m.get('region','')==r: return m['url']
    return candidates[0]['url'] if candidates else None

def hashes(path,cancel):
    crc=0; md=hashlib.md5(); sha=hashlib.sha1(); size=0
    f=open(path,'rb'); archive=None
    try:
        if path.lower().endswith('.zip'):
            archive=zipfile.ZipFile(path)
            members=[x for x in archive.infolist() if not x.filename.endswith('/') and os.path.splitext(x.filename)[1].lower().lstrip('.') in EXT-{'zip','7z'}]
            if len(members)==1:
                f.close(); f=archive.open(members[0]); name=os.path.basename(members[0].filename)
            else: name=os.path.basename(path)
        else: name=os.path.basename(path)
        while True:
            cancel(); b=f.read(262144)
            if not b: break
            size+=len(b); crc=zlib.crc32(b,crc); md.update(b); sha.update(b)
        return dict(romnom=name,romtaille=size,crc='%08x'%(crc&0xffffffff),md5=md.hexdigest(),sha1=sha.hexdigest())
    finally:
        f.close()
        if archive: archive.close()
class DiskLog:
    def __init__(self,path):
        self.path=path
        with open(path,'wb'): pass
    def append(self,msg):
        with open(self.path,'ab') as f:
            f.write((unicode(msg)+'\n').encode('utf-8','replace')); f.flush()
            try: os.fsync(f.fileno())
            except (AttributeError,OSError): pass
    def extend(self,items):
        for item in items: self.append(item)

def memory():
    try: return int(xbmc.getFreeMem())
    except Exception: return None

def deadline(start,seconds):
    if time.time()-start>seconds: raise APIError('Transfer deadline exceeded')

def jpeg_ok(path):
    try:
        with open(path,'rb') as f: return f.read(3)==b'\xff\xd8\xff'
    except IOError: return False

def image_ok(path):
    # Lightweight structural checks; no decoding or recompression.
    try:
        with open(path,'rb') as f:
            head=f.read(24)
            if head.startswith(artwork.PNG):
                if len(head)!=24 or head[8:16]!=b'\x00\x00\x00\x0dIHDR': return False
                w,h=struct.unpack('>II',head[16:24])
                if not w or not h: return False
                f.seek(-12,2)
                return f.read(12)==b'\x00\x00\x00\x00IEND\xaeB`\x82' 
            if head.startswith(b'\xff\xd8\xff'):
                f.seek(-2,2); return f.read(2)==b'\xff\xd9'
    except (IOError,OSError,ValueError): pass
    return False

def replace_media(source,path):
    backup=os.path.join(os.path.dirname(path),'ss_'+hashlib.md5(path.encode('utf-8')).hexdigest()[:12]+'.bak')
    if os.path.exists(backup): raise APIError('Existing recovery backup: '+backup)
    existed=os.path.exists(path)
    if existed: os.rename(path,backup)
    try: os.rename(source,path)
    except Exception:
        if existed: os.rename(backup,path)
        raise
    if existed: os.remove(backup)

class Client:
    def __init__(self,c): self.c=c; self.trace=lambda msg: None; self.ctx=None
    def request(self,url,params=None):
        if params is not None:
            p=dict(devid=self.c['devid'],devpassword=self.c['devpassword'],softname='EmustationScraper',output='json',ssid=self.c['user'],sspassword=self.c['password']); p.update(params)
