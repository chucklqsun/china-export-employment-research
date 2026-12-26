import csv,hashlib,datetime,time,sys,json
from pathlib import Path
from urllib.request import urlopen,Request
from lxml import html
root=Path(__file__).resolve().parent
records=[]
for row in csv.DictReader((root/'data/source_urls.csv').open()):
 p=root/'data/raw'/row['filename']
 try:
  if not p.exists():
   with urlopen(Request(row['url'],headers={'User-Agent':'Mozilla/5.0 (research data download)'}),timeout=18) as r:
    b=r.read(20_000_000)
   doc=html.fromstring(b)
   if len(b)<2000 or not doc.xpath('//title'): raise ValueError('No full HTML title/document')
   p.write_bytes(b)
   time.sleep(.5)
  b=p.read_bytes();doc=html.fromstring(b)
  title=' '.join(doc.xpath('//title')[0].text_content().split())
  if row['kind']=='major' and ('Major Exports' not in title or row['currency'] not in title or row['period'][:4] not in title): raise ValueError('wrong document '+title)
  if len(b)<2000: raise ValueError('short document')
  records.append({**row,'status':'saved','title':title,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'retrieved_or_verified_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
  print(row['filename'],title,len(b),flush=True)
 except Exception as e:
  records.append({**row,'status':'failed','error':repr(e),'retrieved_or_verified_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
  print(row['filename'],'FAILED',repr(e),flush=True)
(root/'data/source_manifest.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
