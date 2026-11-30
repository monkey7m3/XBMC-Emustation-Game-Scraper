# -*- coding: utf-8 -*-
from __future__ import print_function
import os, json, hashlib, shutil, zipfile
import xml.etree.ElementTree as ET

TYPES={'Box - Front':'box-2D','Box - 3D':'box-3D','Screenshot - Gameplay':'ss','Screenshot - Game Title':'sstitle','Clear Logo':'wheel'}

def bucket(key):
    return hashlib.md5(key.encode('utf-8')).hexdigest()[:2]

def rows(path):
    if not os.path.isfile(path): return
    with open(path,'rb') as f:
        for line in f: yield json.loads(line.decode('utf-8'))

class Index:
    def __init__(self,archive,platforms,normalize,cancel,progress):
        self.root=os.path.join(os.path.dirname(archive),'lbidx06')
        self.normalize=normalize; self.cancel=cancel
        with zipfile.ZipFile(archive) as z:
            member=next(x for x in z.namelist() if x.lower().endswith('metadata.xml'))
            info=z.getinfo(member)
            stamp=[1,info.CRC,info.file_size,sorted(platforms)]
            marker=os.path.join(self.root,'ready.json')
            try:
                with open(marker,'rb') as f: ready=json.loads(f.read().decode('utf-8'))
            except (IOError,ValueError): ready=None
            if ready==stamp: return
            if os.path.isdir(self.root): shutil.rmtree(self.root)
            os.makedirs(self.root)
            buffers={}; total=[0]
            def flush():
                for fn,items in buffers.items():
                    with open(os.path.join(self.root,fn),'ab') as out: out.write(b''.join(items))
                buffers.clear(); total[0]=0
            def put(prefix,key,data):
                line=(json.dumps([key,data],ensure_ascii=True)+'\n').encode('ascii')
                buffers.setdefault(prefix+bucket(key)+'.jsonl',[]).append(line); total[0]+=len(line)
                if total[0]>=262144: flush()
            progress('Building LaunchBox index',0,0)
            f=z.open(member); count=0; games=0
            try:
                stack=[]
                for event,e in ET.iterparse(f,events=('start','end')):
                    if event=='start': stack.append(e); continue
                    if len(stack)==2:
                        count+=1
                        if count%128==0: cancel()
                        if count%4096==0:
                            try: percent=min(99,int(100*f.tell()/info.file_size))
                            except (AttributeError,IOError): percent=0
                            progress('Building LaunchBox index',percent,count)
                        if e.tag=='Game':
                            platform=(e.findtext('Platform') or '').lower(); name=e.findtext('Name') or ''; ident=e.findtext('DatabaseID') or ''
                            if platform in platforms and name and ident:
                                fields=['Name','DatabaseID','Developer','Publisher','Genres','ReleaseDate','ReleaseYear','MaxPlayers','Overview']
                                put('g',platform+'|'+normalize(name),dict((k,e.findtext(k) or '') for k in fields)); games+=1
                        elif e.tag=='GameImage':
                            ident=e.findtext('DatabaseID') or ''; kind=TYPES.get(e.findtext('Type') or e.findtext('ImageType')); fn=e.findtext('FileName') or ''
                            if ident and kind and fn: put('i',ident,[kind,fn,e.findtext('Region') or ''])
                        stack[-2].remove(e); e.clear()
                    stack.pop()
                cancel(); flush()
                if not games: raise ValueError('No supported games in LaunchBox database')
                with open(marker,'wb') as out: out.write(json.dumps(stamp).encode('ascii'))
                progress('LaunchBox index ready',100,count)
            finally: f.close()
    def lookup(self,prefix,key):
        for n,(k,data) in enumerate(rows(os.path.join(self.root,prefix+bucket(key)+'.jsonl'))):
            if n%128==0: self.cancel()
            if k==key: yield data
