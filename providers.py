# -*- coding: utf-8 -*-
from __future__ import print_function
import os,re,zipfile,time,xml.etree.ElementTree as ET
try:
    from urllib import quote
except ImportError:
    from urllib.parse import quote
LIB='https://raw.githubusercontent.com/libretro/libretro-database/master/'
THUMB='https://thumbnails.libretro.com/'
LB='https://gamesdb.launchbox-app.com/Metadata.zip'
MAP={
'nes':('Nintendo - Nintendo Entertainment System','Nintendo Entertainment System'), 'famicom':('Nintendo - Nintendo Entertainment System','Nintendo Entertainment System'), 'snes':('Nintendo - Super Nintendo Entertainment System','Super Nintendo Entertainment System'), 'sfc':('Nintendo - Super Nintendo Entertainment System','Super Nintendo Entertainment System'), 'n64':('Nintendo - Nintendo 64','Nintendo 64'), 'gb':('Nintendo - Game Boy','Nintendo Game Boy'), 'gbc':('Nintendo - Game Boy Color','Nintendo Game Boy Color'), 'gba':('Nintendo - Game Boy Advance','Nintendo Game Boy Advance'), 'virtualboy':('Nintendo - Virtual Boy','Nintendo Virtual Boy'), 'fds':('Nintendo - Family Computer Disk System','Nintendo Famicom Disk System'), 'megadrive':('Sega - Mega Drive - Genesis','Sega Genesis'), 'genesis':('Sega - Mega Drive - Genesis','Sega Genesis'), 'mastersystem':('Sega - Master System - Mark III','Sega Master System'), 'gamegear':('Sega - Game Gear','Sega Game Gear'), 'sg1000':('Sega - SG-1000','Sega SG-1000'), '32x':('Sega - 32X','Sega 32X'), 'sega32x':('Sega - 32X','Sega 32X'), 'segacd':('Sega - Mega-CD - Sega CD','Sega CD'), 'psx':('Sony - PlayStation','Sony Playstation'), 'pcengine':('NEC - PC Engine - TurboGrafx 16','NEC TurboGrafx-16'), 'tg16':('NEC - PC Engine - TurboGrafx 16','NEC TurboGrafx-16'), 'atari2600':('Atari - 2600','Atari 2600'), 'atari5200':('Atari - 5200','Atari 5200'), 'atari7800':('Atari - 7800','Atari 7800'), 'lynx':('Atari - Lynx','Atari Lynx'), 'atarilynx':('Atari - Lynx','Atari Lynx'), 'colecovision':('Coleco - ColecoVision','ColecoVision'), 'wonderswan':('Bandai - WonderSwan','WonderSwan'), 'wonderswancolor':('Bandai - WonderSwan Color','WonderSwan Color'), 'ngp':('SNK - Neo Geo Pocket','SNK Neo Geo Pocket'), 'ngpc':('SNK - Neo Geo Pocket Color','SNK Neo Geo Pocket Color')}
def q(s): return quote(s.encode('utf-8'),safe='')
def title(s):
    s=re.sub(r'\s*[\[(].*?[\])]','',s).strip().lower()
    s=re.sub(r', the$','',s); s=re.sub(r'^the ','',s)
    return re.sub('[^a-z0-9]','',s)
def datrows(f):
    buf=[]; active=False
    for line in f:
        line=line.decode('utf-8','replace').strip()
        if re.match(r'^game\s*\(',line): active=True; buf=[]
        elif active and line==')':
            x=' '.join(buf); m=re.search(r'\bname\s+"([^"]+)"',x)
            if m: yield dict(name=m.group(1),crc=re.findall(r'\bcrc\s+([0-9a-fA-F]{8})\b',x),serial=re.findall(r'\bserial\s+"?([\w-]+)',x))
            active=False
        elif active: buf.append(line)
def region_score(name,region):
    tags={'us':('usa','united states'),'eu':('europe','pal'),'jp':('japan',)}.get(region,(region,))
    return 2 if any(t in name.lower() for t in tags) else (1 if '(world)' in name.lower() else 0)
class Public:
    def __init__(self,client,cache,c): self.client=client; self.cache=cache; self.c=c
    def fetch(self,url,path,cancel,limit):
        if os.path.isfile(path): return path
        if not os.path.isdir(self.cache): os.makedirs(self.cache)
        tmp=path+'.tmp'; start=time.time(); f=self.client.request(url); n=0
        try:
            with open(tmp,'wb') as out:
                while True:
                    cancel(); b=f.read(16384)
                    if time.time()-start>900: raise IOError('Database transfer deadline exceeded')
                    if not b: break
                    n+=len(b)
                    if n>limit: raise IOError('Database exceeds size limit')
                    out.write(b)
            os.rename(tmp,path)
        finally:
            f.close()
            if os.path.exists(tmp): os.remove(tmp)
        return path
    def libretro(self,s,name,crc,cancel,choose):
        platform=MAP[s][0]; source='redump' if s in ('psx','segacd') else 'no-intro'; path=os.path.join(self.cache,s+'.dat'); candidates=[]; exact=[]; approximate=[]; count=0
        try:
            self.fetch(LIB+'metadat/'+source+'/'+q(platform+'.dat'),path,cancel,64*1024*1024)
        except Exception as e:
            if type(e).__name__!='Missing': raise
            self.fetch(LIB+'dat/'+q(platform+'.dat'),path,cancel,64*1024*1024)
        stem=os.path.splitext(name)[0]; serial=re.search(r'\b([A-Z]{4})[-_ ]?(\d{5})\b',stem.upper())
        with open(path,'rb') as f:
            for i,row in enumerate(datrows(f)):
                count+=1
                if i%128==0: cancel()
                if crc and crc.lower() in [x.lower() for x in row['crc']]: exact.append(row['name'])
                elif serial and any(re.sub('[^A-Z0-9]','',x.upper())==''.join(serial.groups()) for x in row['serial']): exact.append(row['name'])
                elif title(stem)==title(row['name']): candidates.append(row['name'])
                elif len(title(stem))>=12 and title(row['name']).startswith(title(stem)): approximate.append(row['name'])
        if not count: raise ValueError('Empty DAT database')
        names=sorted(set(exact or candidates or approximate),key=lambda x:(-region_score(x,self.c['region']), bool(re.search(r'\((?:Proto|Beta|Demo|Sample|Unl|Rev)',x,re.I)),x))
        self.diagnostic='DAT records=%s; CRC=%s; exact=%s; name=%s; prefix=%s'%(count,crc,len(exact),len(candidates),len(approximate))
        if not names: return None
        if len(names)>1 and choose:
            i=choose(names); selected=names[i] if i>=0 else None
        elif len(names)==1 or exact or candidates: selected=names[0]
        else: return None
        if not selected: return None
        art=re.sub(r'[&*/:`<>?\\|]','_',selected)
        return dict(name=selected,urls=dict((k,THUMB+q(platform)+'/'+v+'/'+q(art+'.png')) for k,v in [('box-2D','Named_Boxarts'),('ss','Named_Snaps'),('sstitle','Named_Titles'),('wheel','Named_Logos')]), mirror=dict((k,'https://raw.githubusercontent.com/libretro-thumbnails/'+q(platform.replace(' ','_'))+'/master/'+v+'/'+q(art+'.png')) for k,v in [('box-2D','Named_Boxarts'),('ss','Named_Snaps'),('sstitle','Named_Titles'),('wheel','Named_Logos')]))
    def launchbox(self,s,name,cancel,choose,identified=None):
        from lbindex import Index
        path=self.fetch(LB,os.path.join(self.cache,'launchbox.zip'),cancel,256*1024*1024)
        if not hasattr(self,'lbindex'):
            self.lbindex=Index(path,set(v[1].lower() for v in MAP.values()),title,cancel,getattr(self,'progress',lambda *args: None))
        platform=MAP[s][1].lower(); stem=os.path.splitext(name)[0]
        matches=list(self.lbindex.lookup('g',platform+'|'+title(identified or stem)))
        if not matches and identified: matches=list(self.lbindex.lookup('g',platform+'|'+title(stem)))
        if not matches: return None
        if len(matches)>1:
            if not choose: return None
            i=choose([x['Name']+' '+(x['ReleaseDate'] or x['ReleaseYear']) for x in matches])
            if i<0: return None
        else: i=0
        g=matches[i]; urls={}; scores={}
        for kind,fn,region in self.lbindex.lookup('i',g['DatabaseID']):
            score=region_score(region,self.c['region'])
            if kind not in urls or score>scores[kind]:
                urls[kind]='https://images.launchbox-app.com/'+q(fn); scores[kind]=score
        return dict(name=g['Name'],developer=g['Developer'],publisher=g['Publisher'],genre=g['Genres'],year=(g['ReleaseDate'] or g['ReleaseYear'])[:4],players=g['MaxPlayers'],description=g['Overview'],urls=urls)
