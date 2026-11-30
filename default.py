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
            url+='?'+urlencode(dict((k,v.encode('utf-8') if isinstance(v,unicode) else v) for k,v in p.items()))
        if urlsplit(url).scheme!='https': raise APIError('HTTPS required')
        if not hasattr(ssl,'create_default_context'): raise APIError('Python has no verified TLS context support')
        try:
            ctx=self.ctx or ssl.create_default_context()
            # Optional CA bundle copied by user, if system trust store is absent.
            ca=os.path.join(os.path.dirname(__file__),'cacert.pem')
            if os.path.isfile(ca): ctx.load_verify_locations(ca)
            self.ctx=ctx
            self.trace('HTTPS open: '+urlsplit(url).netloc)
            return urlopen(Request(url,headers={'User-Agent':'EmustationScraper/0.6'}),timeout=15,context=ctx)
        except HTTPError as e:
            e.close()
            if e.code==404: raise Missing('HTTP 404')
            raise APIError('HTTP %s (check credentials, quota or service)'%e.code)
        except Exception as e:
            # Avoid logging URLs containing credentials.
            raise APIError('HTTPS failed: '+type(e).__name__+'; check TLS, CA and clock')
    def api(self,endpoint,p):
        f=self.request(BASE+endpoint+'.php',p)
        try: data=f.read(4*1024*1024+1)
        finally: f.close()
        if len(data)>4*1024*1024: raise APIError('API response too large')
        try: return json.loads(data.decode('utf-8')).get('response',{})
        except Exception: raise APIError('Invalid API response; check credentials or quota')
    def match(self,system,path,cancel,choose):
        name=os.path.basename(path); sid=SYSTEMS[system]
        if self.c['matching']=='hash' and os.path.splitext(name)[1].lower().lstrip('.') not in DISC|{'7z'}:
            p=hashes(path,cancel); p['systemeid']=sid; p['romtype']='rom'
            try:
                g=self.api('jeuInfos',p).get('jeu')
                if g: return g
            except Missing: pass
        title=re.sub(r'\([^)]*\)|\[[^]]*\]',' ',os.path.splitext(name)[0]).strip()
        title=re.sub(r'\s+',' ',title)
        r=self.api('jeuRecherche',dict(systemeid=sid,recherche=title)); games=r.get('jeux',[])
        if isinstance(games,dict): games=[games]
        exact=[g for g in games if any(norm(clean(n))==norm(title) for n in g.get('noms',[]))]
        if len(exact)==1: selected=exact[0]
        elif choose and games:
            i=choose([pick(g.get('noms',[]),'region',self.c['region']) or str(g.get('id')) for g in games]); selected=games[i] if i>=0 else None
        else: selected=None
        if not selected: raise Missing('No unambiguous match')
        return self.api('jeuInfos',dict(systemeid=sid,gameid=selected['id'])).get('jeu') or selected
    def download(self,url,path,cancel,video=False):
        mkdir(os.path.dirname(path)); tmp=os.path.join(os.path.dirname(path),'ss_download.tmp'); converted=tmp+'.jpg'; size=0; start=time.time(); f=self.request(url)
        try:
            with open(tmp,'wb') as out:
                while True:
                    cancel(); deadline(start,120); b=f.read(16384); deadline(start,120)
                    if not b: break
                    size+=len(b)
                    if size>(80 if video else 4)*1024*1024: raise APIError('Media exceeds size limit')
                    out.write(b)
            f.close(); self.trace('Download complete: %d bytes'%size)
            with open(tmp,'rb') as inp: head=inp.read(16)
            if video:
                if head[4:8]!=b'ftyp': raise APIError('Not an MP4 video')
            elif not (head.startswith(b'\xff\xd8\xff') or head.startswith(b'\x89PNG\r\n\x1a\n')): raise APIError('Not JPEG or PNG artwork')
            if not video and not image_ok(tmp): raise APIError('Invalid or incomplete image')
            if not video and self.c.get('convert_png',False) and head.startswith(artwork.PNG):
                self.trace('PNG conversion start'); artwork.convert(tmp,converted,cancel); self.trace('PNG conversion complete')
            source=converted if os.path.exists(converted) else tmp
            if not video and not image_ok(source): raise APIError('Invalid image output')
            cancel(); replace_media(source,path)
            self.trace('Installed '+('converted JPEG' if source==converted else 'original bytes'))
        finally:
            f.close()
            if os.path.exists(tmp): os.remove(tmp)
            if os.path.exists(converted): os.remove(converted)

class App:
    def __init__(self):
        self.d=xbmcgui.Dialog(); self.root=xbmc.translatePath('Special://root/'); self.home=os.path.join(self.root,'emustation'); self.store=os.path.dirname(__file__); self.config=os.path.join(self.store,'settings.json'); self.log=os.path.join(self.store,'last.log'); self.c=DEFAULT.copy()
        if os.path.isfile(self.config): self.c.update(json.loads(read(self.config).decode('utf-8')))
        self.rom=self.path('Custom_Roms_Path','roms'); self.media=self.path('Custom_Media_Path','media'); self.syn=os.path.join(self.home,'synopsis')
    def path(self,key,default):
        return xbmc.getInfoLabel('Skin.String('+key+')') if xbmc.getCondVisibility('Skin.String('+key+')') else os.path.join(self.home,default)
    def save(self): write(self.config,json.dumps(self.c).encode('utf-8'))
    def keyboard(self,key,secret=False):
        k=xbmc.Keyboard(self.c[key],key,secret); k.doModal()
        if k.isConfirmed(): self.c[key]=k.getText(); self.save()
    def settings(self):
        keys=['provider','fallback','fallback_artwork','fallback_metadata','user','password','devid','devpassword','region','language','matching','overwrite','convert_png','metadata','batch_size','pause_seconds','min_free_mb']+[x[0] for x in MEDIA]
        while True:
            labels=[k+': '+('********' if self.c[k] and k in ('password','devpassword') else str(self.c[k])) for k in keys]
            i=self.d.select('Scraper settings',labels)
            if i<0: return
            k=keys[i]
            if isinstance(self.c[k],bool): self.c[k]=not self.c[k]; self.save()
            elif k=='provider':
                choices=['libretro','launchbox','automatic','screenscraper']; n=self.d.select('Provider',choices)
                if n>=0: self.c[k]=choices[n]; self.save()
            elif k=='matching': self.c[k]='name' if self.c[k]=='hash' else 'hash'; self.save()
            elif k in ('batch_size','pause_seconds','min_free_mb'):
                old=self.c[k]; self.keyboard(k)
                try:
                    if not 0<=int(self.c[k])<=10000: raise ValueError()
                except ValueError: self.c[k]=old; self.save()
            else: self.keyboard(k,k in ('password','devpassword'))
    def systems(self): return sorted(s for s in SYSTEMS if os.path.isdir(os.path.join(self.rom,s)))
    def jobs(self,s):
        folder=os.path.join(self.rom,s); out=[]; names=os.listdir(folder)
        n64={}
        if s=='n64':
            try:
                tree=ET.parse(os.path.join(self.home,'gamelists',s,'gamelist.xml'))
                for item in tree.iter('item'):
                    thumb=item.findtext('thumbnail') or ''
                    for click in item.findall('onclick'):
                        m=re.search(r'launcher\.py,[^,]+,(.*?)-CRC-[^,]*,,',click.text or '')
                        if m: n64[m.group(1).lower()]=os.path.splitext(thumb)[0]
            except Exception: pass
        for name in sorted(names):
            path=os.path.join(folder,name); stem,ext=os.path.splitext(name.lower()); ext=ext.lstrip('.')
            if not os.path.isfile(path) or ext not in EXT: continue
            if s in ('psx','segacd') and ext not in DISC: continue
            if s in ('psx','segacd') and ext=='iso' and any(x.lower()==stem+'.cue' for x in names): continue
            key=n64.get(name.lower()) if s=='n64' else stem
            if not key or len(key)>38 or '/' in key or '\\' in key: continue
            out.append((s,path,key))
        return out
    def targets(self,s,path,key):
        if self.c['metadata']:
            yield ('metadata',os.path.join(self.syn,ALIASES.get(s,s),key+'.txt'))
        for folder,kind in MEDIA:
            if self.c[folder]: yield (kind,os.path.join(self.media,s,folder,key+('.mp4' if folder=='videos' else '.jpg')))
    def run(self,jobs,manual=False,restore=False):
        if self.c['provider']=='screenscraper' and (not self.c['devid'] or not self.c['devpassword']):
            self.d.ok('ScreenScraper','Enter authorized developer credentials in Settings first.'); return
        p=xbmcgui.DialogProgress(); p.create('Game scraper','Preparing'); counts=dict(done=0,skipped=0,missing=0,errors=0,identified=0,incomplete=0,unidentified=0,files=0); lines=DiskLog(self.log); client=Client(self.c); client.trace=lines.append; public=Public(client,os.path.join(self.store,'cache'),self.c)
        def cancel():
            if p.iscanceled(): raise Stop()
            m=memory()
            if m is not None and m<int(self.c['min_free_mb']):
                lines.append('Low memory: %s MB'%m); raise Stop()
        def index_progress(stage,percent,records):
            lines.append('%s: %s%%, %s records, free MB=%s'%(stage,percent,records,memory()))
            p.update(percent,stage,'%s records processed'%records,'First build only; Cancel to stop')
        public.progress=index_progress
        checkpoint=os.path.join(self.store,'resume.json')
        signature=hashlib.sha1(repr((jobs,restore,self.c['provider'],self.c['convert_png'],self.c['overwrite'],self.c['metadata'],self.c['fallback'],self.c['fallback_artwork'],self.c['fallback_metadata'],[x for x in MEDIA if self.c[x[0]]])).encode('utf-8')).hexdigest(); offset=0
        if os.path.isfile(checkpoint):
            try:
                saved=json.loads(read(checkpoint).decode('utf-8'))
                if saved['signature']==signature and 0<saved['index']<len(jobs) and self.d.yesno('Resume scrape','Resume at game %d?'%(saved['index']+1)): offset=saved['index']
            except Exception: pass
        try:
            for i in range(offset,len(jobs)):
                s,path,key=jobs[i]
                write(checkpoint,json.dumps(dict(signature=signature,index=i)).encode('utf-8'))
                if int(self.c['batch_size'])>0 and counts['done']+counts['missing']+counts['errors']>=int(self.c['batch_size']):
                    lines.append('Batch limit reached; resume available'); break
                lines.append('START %s/%s free MB=%s'%(s,os.path.basename(path),memory()))
                cancel(); name=os.path.basename(path); p.update(int(100*i/max(1,len(jobs))),s,name,'Matching game')
                targets=[(kind,dest) for kind,dest in self.targets(s,path,key) if (restore and dest.endswith('.jpg') and os.path.isfile(dest)) or (not restore and (self.c['overwrite'] or not os.path.isfile(dest) or (dest.endswith('.jpg') and not image_ok(dest))))]
                if not targets: counts['skipped']+=1; continue
                try:
                    def choose(labels): return self.d.select('Select matching game',labels)
                    selector=choose if manual else None
                    mode=self.c['provider']; order=['libretro','launchbox'] if mode=='automatic' else [mode]
                    if self.c['fallback'] and mode!='screenscraper':
                        for provider in ('libretro','launchbox'):
                            if provider not in order: order.append(provider)
                        if self.c['devid'] and self.c['devpassword']: order.append('screenscraper')
                    pending=list(targets); matched=False; supplied=0; errors=[]; crc=None; identified=None
                    for provider in order:
                        if not pending: break
                        eligible=[(k,d) for k,d in pending if provider==order[0] or self.c['fallback_metadata' if k=='metadata' else 'fallback_artwork']]
                        if not eligible: continue
                        if provider=='libretro' and all(k=='metadata' for k,d in eligible): continue
                        cancel(); lines.append('Provider start: '+provider); p.update(int(100*i/max(1,len(jobs))),s,name,provider)
                        try:
                            if provider=='screenscraper':
                                g=client.match(s,path,cancel,selector)
                            elif provider=='libretro':
                                if self.c['matching']=='hash' and os.path.splitext(name)[1].lower().lstrip('.') not in DISC|{'7z'}:
                                    crc=hashes(path,cancel)['crc']
                                g=public.libretro(s,name,crc,cancel,selector)
                            else: g=public.launchbox(s,name,cancel,selector,identified)
                            if provider=='libretro': lines.append(s+'/'+name+': '+getattr(public,'diagnostic','No DAT diagnostics'))
                            if not g:
                                lines.append(provider+': no selected game'); continue
                            matched=True
                            if provider=='libretro': identified=g['name']
                            lines.append(provider+': identified '+g['name'] if provider!='screenscraper' else provider+': identified game')
                            for kind,dest in eligible:
                                cancel()
                                try:
                                    if kind=='metadata':
                                        if provider=='libretro': continue
                                        if provider=='screenscraper': data=synopsis(g,name,self.c)
                                        else:
                                            fields=[('Name',g['name']),('Filename',name),('Release Year',g['year']),('Developer',g['developer']),('Publisher',g['publisher']),('Genre',g['genre']),('Players',g['players'])]
                                            data=('\n'.join(k+': '+clean(v) for k,v in fields)+'\n_________________________\n'+g['description']+'\n').encode('utf-8')
                                        write(dest,data)
                                    else:
                                        url=media_url(g,kind,self.c['region']) if provider=='screenscraper' else g['urls'].get(kind)
                                        if not url: continue
                                        try:
                                            lines.append('Download start: '+kind+' -> '+dest)
                                            client.download(g.get('mirror',{}).get(kind) or url,dest,cancel,kind=='video')
                                        except (Missing,APIError):
                                            mirror=url if g.get('mirror',{}).get(kind) else None
                                            if not mirror: raise
                                            lines.append('GitHub download failed; trying thumbnail server')
                                            client.download(mirror,dest,cancel,kind=='video')
                                        lines.append(provider+': saved '+kind+' to '+dest)
                                    pending.remove((kind,dest)); supplied+=1
                                except Missing as e: lines.append(provider+': '+kind+' unavailable ('+str(e)+')'); continue
                                except APIError as e: errors.append(provider+': '+str(e)); lines.append(errors[-1])
                        except Stop: raise
                        except Missing as e: lines.append(provider+': database or lookup '+str(e)); continue
                        except Exception as e: errors.append(provider+': '+str(e) if isinstance(e,APIError) else provider+': '+type(e).__name__)
                    counts['identified' if matched else 'unidentified']+=1
                    if matched and pending: counts['incomplete']+=1
                    counts['files']+=supplied
                    if not supplied:
                        if errors: raise APIError('; '.join(errors))
                        raise Missing('Identified game but no requested media retrieved' if matched else 'No game identified')
                    unavailable=[k for k,d in pending]
                    if errors: lines.extend(errors)
                    counts['done']+=1; lines.append(s+'/'+name+': matched; unavailable '+','.join(unavailable))
                except Missing as e: counts['missing']+=1; lines.append(s+'/'+name+': '+str(e))
                except APIError as e:
                    counts['errors']+=1; lines.append(s+'/'+name+': '+str(e))
                except Stop: raise
                except Exception as e: counts['errors']+=1; lines.append(s+'/'+name+': '+type(e).__name__)
                gc.collect(); lines.append('END free MB=%s'%memory()); time.sleep(max(0,min(10,float(self.c['pause_seconds']))))
            else:
                if os.path.exists(checkpoint): os.remove(checkpoint)
        except Stop: lines.append('Cancelled or low memory')
        finally: p.close()
        self.d.ok('Scrape results','Matched %(done)s / skipped %(skipped)s'%counts,'Identified %(identified)s / unidentified %(unidentified)s'%counts,'Incomplete %(incomplete)s / files %(files)s / errors %(errors)s'%counts)
        if counts['done'] and self.d.yesno('Refresh game lists','Open existing ROM scanner now?'):
            xbmc.executebuiltin('RunScript(special://emustation_scripts/create_rom_lists.py,manual,0)'); return True
    def repair(self):
        systems=self.systems(); n=self.d.select('Restore artwork: select system',systems)
        if n<0: return
        s=systems[n]
        if not self.d.yesno('Restore original artwork',s,'Replace existing enabled artwork from provider?','Includes custom artwork; missing downloads leave files intact.'): return
        old=self.c['convert_png']; self.c['convert_png']=False
        try: return self.run(self.jobs(s),restore=True)
        finally: self.c['convert_png']=old
    def install(self):
        # Use native scripts menu as primary entry; optional favourite XML registration.
        path=xbmc.translatePath('special://profile/favourites.xml'); cmd='RunScript('+os.path.join(self.store,'default.py')+')'
        if os.path.isfile(path):
            original=read(path); tree=ET.fromstring(original)
            backup=os.path.join(os.path.dirname(path),'favourites.scraper.bak')
            if not os.path.exists(backup): write(backup,original)
        else: tree=ET.Element('favourites')
        if not any(x.text==cmd for x in tree.findall('favourite')):
            ET.SubElement(tree,'favourite',{'name':'Game Scraper'}).text=cmd; write(path,ET.tostring(tree,encoding='utf-8'))
        self.d.ok('Game scraper','Favourite added. Restart dashboard to reload favourites.','Scripts menu remains available.')
    def main(self):
        while True:
            i=self.d.select('Game Scraper',['Scrape all supported systems','Scrape selected system','Scrape individual game','Scraper settings','Test connection','View last results','Add dashboard favourite','Restore original artwork (system)','Retry incomplete games (system)','Exit'])
            if i<0 or i==9: return
            if i==7:
                if self.repair(): return
                continue
            if i==3: self.settings(); continue
            if i==4:
                try:
                    client=Client(self.c)
                    if self.c['provider']=='screenscraper': client.api('ssuserInfos',{})
                    else:
                        url='https://gamesdb.launchbox-app.com/Metadata.zip' if self.c['provider']=='launchbox' else 'https://raw.githubusercontent.com/libretro/libretro-database/master/README.md'
                        response=client.request(url); response.close()
                    self.d.ok('Connection','HTTPS request successful')
                except Exception as e: self.d.ok('Connection failed',str(e))
                continue
            if i==5:
                if os.path.isfile(self.log): self.d.select('Last results',read(self.log).decode('utf-8').splitlines()[-100:])
                else: self.d.ok('Last results','No scrape yet')
                continue
            if i==6: self.install(); continue
            systems=self.systems()
            if not systems: self.d.ok('Game scraper','No supported ROM folders found'); continue
            if i==0: jobs=[j for s in systems for j in self.jobs(s)]
            else:
                n=self.d.select('Select system',systems)
                if n<0: continue
                jobs=self.jobs(systems[n])
                if i==2 and jobs:
                    n=self.d.select('Select game',[os.path.basename(j[1]) for j in jobs])
                    if n<0: continue
                    jobs=[jobs[n]]
            if not jobs: self.d.ok('Game scraper','No eligible games. Scan N64 games first.'); continue
            if i==8:
                old=self.c['overwrite']; self.c['overwrite']=False
                try:
                    if self.run(jobs): return
                finally: self.c['overwrite']=old
            elif self.run(jobs,i==2): return
if __name__=='__main__' and xbmc:
    try: App().main()
    except Exception as e: xbmcgui.Dialog().ok('Game scraper error',type(e).__name__,'Check xbmc.log or configuration.')
