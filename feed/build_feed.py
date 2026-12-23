"""Collects headlines from public feeds into feed.json. Standard library only. Titles and links, nothing else copied."""
import json,re,sys,math,html,time,urllib.request,calendar
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from datetime import datetime,timezone
NOW=time.time();H=3600
F=[ # section, outlet, address, how many, oldest in hours
('world','BBC','https://feeds.bbci.co.uk/news/world/rss.xml',60,72),('world','Al Jazeera','https://www.aljazeera.com/xml/rss/all.xml',60,72),('world','The Guardian','https://www.theguardian.com/world/rss',60,72),('world','DW','https://rss.dw.com/rdf/rss-en-world',60,72),('world','France 24','https://www.france24.com/en/rss',60,72),('world','Fox News','https://moxie.foxnews.com/google-publisher/world.xml',60,72),('world','Fox News','https://moxie.foxnews.com/google-publisher/latest.xml',60,72),('world','NBC News','https://feeds.nbcnews.com/nbcnews/public/news',60,72),('world','CBS News','https://www.cbsnews.com/latest/rss/main',60,72),('world','ABC News','https://abcnews.go.com/abcnews/topstories',60,72),('world','New York Times','https://rss.nytimes.com/services/xml/rss/nyt/World.xml',70,72),('world','Wall Street Journal','https://feeds.content.dowjones.io/public/rss/RSSWorldNews',70,72),('world','Washington Post','https://feeds.washingtonpost.com/rss/world',60,72),
('intel','US War Department','https://www.war.gov/DesktopModules/ArticleCS/RSS.ashx?max=10&ContentType=1&Site=945',4,240),('intel','USNI News','https://news.usni.org/feed',6,168),('intel','Military Times','https://www.militarytimes.com/arc/outboundfeeds/rss/?outputType=xml',5,120),('intel','Defense News','https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml',4,120),('intel','Crisis Group','https://www.crisisgroup.org/rss',3,240),('intel','War on the Rocks','https://warontherocks.com/feed/',3,120),('intel','Bellingcat','https://www.bellingcat.com/feed/',2,400),
('cyber','CISA','https://www.cisa.gov/cybersecurity-advisories/all.xml',8,168),('cyber','BleepingComputer','https://www.bleepingcomputer.com/feed/',8,96),('cyber','The Record','https://therecord.media/feed',5,96),('cyber','The Hacker News','https://feeds.feedburner.com/TheHackersNews',6,72),('cyber','Krebs on Security','https://krebsonsecurity.com/feed/',2,240),('cyber','FBI IC3','https://www.ic3.gov/PSA/RSS',3,1000),
('health','CDC travel notices','https://wwwnc.cdc.gov/travel/rss/notices.xml',10,1000),('health','CDC health alerts','https://tools.cdc.gov/api/v2/resources/media/132608.rss',5,1500),('health','WHO','https://www.who.int/rss-feeds/news-english.xml',6,240),('health','FDA recalls','https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/recalls/rss.xml',5,240),
('travel','State Department','https://travel.state.gov/_res/rss/TAsTWs.xml',40,9000),
('disaster','GDACS','https://www.gdacs.org/xml/rss.xml',230,240),('disaster','Hurricane Center','https://www.nhc.noaa.gov/index-at.xml',3,72),
('out','Cloudflare','https://www.cloudflarestatus.com/history.rss',4,24),('out','Amazon Web Services','https://status.aws.amazon.com/rss/all.rss',5,24),('out','Microsoft Azure','https://azure.status.microsoft/en-us/status/feed/',5,24),('out','GitHub','https://www.githubstatus.com/history.rss',3,24),('out','Google Cloud','https://status.cloud.google.com/en/feed.atom',3,24)]
def get(u):
    q=urllib.request.Request(u,headers={'User-Agent':'30DaysFeed/1.0 (family guide; headlines and links only)'})
    with urllib.request.urlopen(q,timeout=25) as r: return r.read(8_000_000)
def when(s):
    if not s: return None
    s=s.strip()
    try: return parsedate_to_datetime(s).timestamp()
    except Exception: pass
    try: 
        d=datetime.fromisoformat(s.replace('Z','+00:00')); return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except Exception: return None
clean=lambda s:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',html.unescape(s or '')))).strip()
def items(b):
    r=ET.fromstring(b);o=[]
    for i in r.iter():
        if i.tag.split('}')[-1] not in('item','entry'): continue
        d={}
        for c in i:
            k=c.tag.split('}')[-1].lower()
            if k=='link': v=c.get('href') or c.text
            else: v=c.text
            if v and k not in d: d[k]=v
        t=when(d.get('pubdate') or d.get('published') or d.get('updated') or d.get('date'))
        o.append((clean(d.get('title'))[:180],(d.get('link') or d.get('guid') or '').strip(),t,clean(d.get('description') or d.get('summary') or '')[:260],d))
    return o
def one(f):
    s,n,u,k,old=f
    try: r=items(get(u))
    except Exception as e: return f,None,type(e).__name__
    o=[]
    for t,l,w,d,x in r:
        if not t or not re.match(r'https?://',l): continue
        if w is None: w=NOW if s!='out' else 0
        if w>NOW+H: w=NOW
        if NOW-w>old*H: continue
        if n=='GDACS' and x.get('alertlevel','').lower() not in('orange','red'): continue
        if s=='out' and re.search(r'RESOLVED|completed|scheduled|maintenance',t+' '+d,re.I): continue
        if len(re.findall(r'[A-Za-z]',t))<len(t)*.4 or (n=='FDA recalls' and re.search('allerg|undeclared',t,re.I)) or (n=='Hurricane Center' and 'season runs' in t) or (s=='travel' and 'Level 4' not in t): continue
        o.append((t,l.replace('http://','https://') if n!='GDACS' else l,w,d))
    o.sort(key=lambda a:-a[2]); return f,o[:k],None
STOP=set('the a an of to in on for and or at by with from as is are was were be been has have had it its his her their he she they them this that than after before over into amid says say said will would could may might not no new live updates update video watch who what why how when where more most about out up down off us u.s u.s. than but if just year years day days week month people man woman men women two three four five first last news latest report reports reported here know top photos opinion analysis told tell one all can do does did been between during against under while also amid still'.split())
def toks(s): return [re.sub(r"(ies|es|s)$",'',w) if len(w)>4 else w for w in re.findall(r"[a-z][a-z'\-]+",s.lower().replace("’","'").replace("'s",'')) if w not in STOP and len(w)>2]
def big(W):
    W=[w for w in W if NOW-w[2]<36*H];D=[Counter(toks(w[0])*2+toks(w[3])) for w in W];N=len(W)
    df=Counter(k for d in D for k in d);V=[]
    for d in D:
        v={k:c*math.log(1+N/df[k]) for k,c in d.items()};n=math.sqrt(sum(x*x for x in v.values())) or 1;V.append({k:x/n for k,x in v.items()})
    cos=lambda a,b:sum(x*b.get(k,0) for k,x in a.items());G=[]
    for i in sorted(range(N),key=lambda i:-W[i][2]):
        best,bs=None,.26
        for g in G:
            s=cos(V[i],g['c'])/ (math.sqrt(sum(x*x for x in g['c'].values())) or 1)
            if s>bs: best,bs=g,s
        if not best: best={'m':[],'c':Counter()};G.append(best)
        best['m'].append(i)
        for k,x in V[i].items(): best['c'][k]+=x
    o=[]
    for g in G:
        by={}
        for i in g['m']: by.setdefault(W[i][4],i)
        if len(by)<3: continue
        c=max(by.values(),key=lambda i:cos(V[i],g['c'])); 
        o.append({'h':W[c][0],'n':len(by),'t':int(max(W[i][2] for i in g['m'])),'s':[[n,W[i][1],W[i][0]] for n,i in sorted(by.items(),key=lambda a:-W[a[1]][2])]})
    o.sort(key=lambda x:(-(x['n']+(4 if sum(bool(HOT.search(s[2])) for s in x['s'])*2>=x['n'] else 0)),-x['t'])); return o[:10]
# Places and topics worth knowing about before they get loud. Edit freely.
WATCH=[('Cuba',r'\bcuba|havana|guant[aá]namo|d[ií]az-canel'),('Iran',r'\biran|tehran|hormuz'),('Russia and Ukraine',r'\bukrain|\brussia|kremlin|putin|zelensk'),('China and Taiwan',r'\btaiwan|\bchina\b|\bbeijing|south china sea'),('North Korea',r'north korea|pyongyang|kim jong'),('Venezuela',r'venezuela|caracas'),('Israel, Gaza, Lebanon',r'\bisrael|\bgaza|hezbollah|\bhamas'),('Yemen and Red Sea',r'\bhouthi|\byemen|red sea'),('Nuclear',r'\bnuclear|radiation|radioactive'),('Disease outbreaks',r'outbreak|\bebola|bird flu|h5n1|measles|cholera|marburg|pandemic|nipah|\bmers\b'),('Power, internet, phones',r'blackout|power outage|power grid|internet outage|cell service|undersea cable|ransomware|cyberattack|cyber attack')]
def watch(W):
    o=[]
    for n,p in WATCH:
        m=[w for w in sorted(W,key=lambda a:-a[2]) if re.search(p,w[0],re.I)];by=[];seen=set()
        for w in m:
            if w[4] in seen: continue
            seen.add(w[4]);by.append([w[0],w[4],w[1],int(w[2])])
        if by: o.append([n,len(seen),by[:4]])
    return o
HOT=re.compile(r'war\b|strike|attack|missile|invasion|troops|military|kill|bomb|nuclear|ebola|outbreak|earthquake|hurricane|storm|flood|wildfire|outage|blackout|hack|cyber|ceasefire|sanction|evacuat|emergency|shoot|explosion|tsunami',re.I)
def main(out):
    with ThreadPoolExecutor(10) as p: R=list(p.map(one,F))
    S={};err=[]
    for f,o,e in R:
        if e: err.append(f[1]+': '+e); continue
        for t,l,w,d in o: S.setdefault(f[0],[]).append((t,l,w,d,f[1]))
    W=S.pop('world',[]);sec={}
    for k,v in S.items():
        seen=set();u=[]
        for x in sorted(v,key=(lambda a:a[0]) if k=='travel' else (lambda a:-a[2])):
            q=x[0].lower()
            if q in seen: continue
            seen.add(q);u.append([x[0],x[4],x[1],int(x[2])])
        sec[k]=u[:40 if k=='travel' else 20]
    ok=len(F)-len(err)
    j={'t':int(NOW),'big':big(W),'watch':watch(W+[x for x in S.get('intel',[])]+[x for x in S.get('health',[])]),'sec':sec,'src':ok,'of':len(F),'err':err}
    if ok<len(F)*.4: sys.exit('Too many feeds failed: '+'; '.join(err))
    json.dump(j,open(out,'w'),ensure_ascii=False,separators=(',',':'));return j
if __name__=='__main__':
    j=main(sys.argv[1] if len(sys.argv)>1 else 'feed.json')
    print(j['src'],'of',j['of'],'feeds;',len(j['big']),'big;',{k:len(v) for k,v in j['sec'].items()},j['err'])
