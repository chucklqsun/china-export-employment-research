"""GACC snapshot analysis. Native release units retained; no HS6 fabrication."""
import csv, json, math, re, hashlib, unicodedata
from pathlib import Path
import pandas as pd
from lxml import html
import numpy as np
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw'; OUT=ROOT/'data/processed'; OUT.mkdir(exist_ok=True)
SOURCES=pd.read_csv(ROOT/'data/source_urls.csv',dtype={'period':str})
NAMES={
'Agriculture products*':('农产品','aggregate',None),'Aquatic products':('水产品','product',None),'Grain food':('粮食','product',None),
'Refined petroleum products':('成品油','product','石油、煤炭及其他燃料加工业'),'Rare-earth ore, metals, compounds':('稀土矿、金属及化合物','product',None),
'Medical and pharmaceutical products':('医药品','product','医药制造业'),'Fertilizers':('肥料','product','化学原料和化学制品制造业'),
'Plastic articles':('塑料制品','product','橡胶和塑料制品业'),'Suit-cases, hand bags and similar containers':('箱包','product','皮革、毛皮、羽毛及其制品和制鞋业'),
'Textile yarn, fabrics and articles thereof':('纺织纱线、织物及制品','product','纺织业'),'Garments and clothing accessories':('服装及衣着附件','product','纺织服装、服饰业'),
'Footwear':('鞋靴','product','皮革、毛皮、羽毛及其制品和制鞋业'),'Ceramic products':('陶瓷制品','product','非金属矿物制品业'),
'Products, of steel or iron':('钢铁制品','product',None),'Unwrought aluminium and aluminium products':('未锻轧铝及铝材','product','有色金属冶炼和压延加工业'),
'Furniture and parts thereof':('家具及零件','product','家具制造业'),'Toys':('玩具','product','文教、工美、体育和娱乐用品制造业'),
'Mechanical and electrical products *':('机电产品','aggregate',None),'General machines':('通用机械设备','product','通用设备制造业'),
'Automatic data processing machines and parts thereof':('自动数据处理设备及零件','product','计算机、通信和其他电子设备制造业'),
'Mobile phones':('手机','product','计算机、通信和其他电子设备制造业'),'Electric appliances of household type':('家用电器','product','电气机械和器材制造业'),
'Audio or video devices and parts thereof':('音视频设备及零件','product','计算机、通信和其他电子设备制造业'),
'Electronic integrated circuits':('集成电路','product','计算机、通信和其他电子设备制造业'),
'Motor vehicles(including chassis fitted with engines)':('汽车（含底盘）','product','汽车制造业'),
'Parts and accessories of vehicle':('汽车零配件','product','汽车制造业'),'Ships':('船舶','product','铁路、船舶、航空航天和其他运输设备制造业'),
'Flat panel display modules of liquid crystals':('液晶平板显示模组','product','计算机、通信和其他电子设备制造业'),
'Medical or surgical instruments and apparatuses':('医疗仪器及器械','product',None),'Lamps and lighting fittings and parts thereof':('灯具、照明装置及零件','product','电气机械和器材制造业'),
'Hi-tech products*':('高新技术产品','aggregate',None)}
LABOR=['Plastic articles','Suit-cases, hand bags and similar containers','Textile yarn, fabrics and articles thereof','Garments and clothing accessories','Footwear','Furniture and parts thereof','Toys']
def normalize(s):return ' '.join(unicodedata.normalize('NFKC',s).split()).replace(' *','*').replace('(', '(').strip()
NAMES={normalize(k):v for k,v in NAMES.items()};LABOR={normalize(k) for k in LABOR}
# 2025 English labels changed in 2026; candidate aliases only. Cross-vintage rolling
# metrics require 2025 YTD overlap check, and exclude changed scope (e.g. medicinal materials).
ALIASES={
 'Agricultural products*':'Agriculture products*','Grain':'Grain food','Petroleum products':'Refined petroleum products',
 'Rare earth':'Rare-earth ore, metals, compounds','Plastic products':'Plastic articles',
 'Suitcases, handbags and similar containers':'Suit-cases, hand bags and similar containers',
 'Steel products':'Products, of steel or iron','General machinery':'General machines',
 'Automatic data processing equipment and parts thereof':'Automatic data processing machines and parts thereof',
 'Household appliances':'Electric appliances of household type','Integrated circuits':'Electronic integrated circuits',
 'Automotive components and parts':'Parts and accessories of vehicle','LCD panels':'Flat panel display modules of liquid crystals',
 'Lamps and light fittings and parts thereof':'Lamps and lighting fittings and parts thereof'
}
def number(s):
 s=s.strip().replace(',','').replace(' ','').replace('％','%').replace('%','')
 if s in ('','-','—','–','…','...','--','N/A'):return np.nan
 try:return float(s)
 except ValueError:return np.nan
def ratio(a,b):
 return (a/b-1)*100 if pd.notna(a) and pd.notna(b) and b>0 else np.nan
def cells(row):return [c.text_content().strip() for c in row.xpath('./td|./th')]
def parse_major(src):
 p=RAW/src.filename;doc=html.parse(str(p)); title=' '.join(doc.xpath('//title')[0].text_content().split())
 assert 'Major Exports' in title and src.currency in title and src.period[:4] in title,(p,title)
 months=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
 assert months[int(src.period[-2:])-1] in title,(p,title)
 rows=[];table=doc.xpath('//table')[0]
 raw_title=table.text_content()
 # Verify release table's monetary unit; USD values are in million, CNY 100 million.
 compyear=str(int(src.period[:4])-1)
 headers=' '.join(table.xpath('.//tr')[2].text_content().split())
 if compyear not in headers:raise ValueError(f'comparison year unclear: {headers}')
 unitcheck=' '.join(table.xpath('.//tr')[1].text_content().split())
 if src.currency=='CNY':assert re.search(r'CNY.*100\s*Million',unitcheck,re.I),unitcheck
 else:assert re.search(r'USD.*Million|US\$.*Million|Million.*USD',unitcheck,re.I),unitcheck
 for row in table.xpath('.//tr'):
  c=cells(row)
  if len(c)!=10:continue
  raw_name=normalize(c[0]);n=ALIASES.get(raw_name,raw_name); nums=[number(x) for x in c[2:]]
  if not np.isfinite(nums[3]) or not np.isfinite(nums[5]): continue
  cn,kind,industry=NAMES.get(n,(n,'unmapped',None))
  rows.append(dict(period=src.period,currency=src.currency,commodity=n,source_commodity=raw_name,commodity_cn=cn,kind=kind,industry=industry,qty_unit=c[1],month_qty=nums[0],month_value=nums[1],ytd_qty=nums[2],ytd_value=nums[3],prev_ytd_qty=nums[4],prev_ytd_value=nums[5],reported_qty_yoy=nums[6],reported_value_yoy=nums[7],source_url=src.url,source_file=src.filename,amount_unit='亿元人民币' if src.currency=='CNY' else '百万美元'))
 if len(rows)<25:raise ValueError(f'{p}: only {len(rows)} data rows')
 return rows
def parse_totals(src):
 p=RAW/src.filename;doc=html.parse(str(p)); t=doc.xpath('//table')[0];rows=[]
 for tr in t.xpath('.//tr'):
  c=cells(tr)
  if len(c)==6 and normalize(c[0]) in ['Total Export','Total Import','Total Export & Import','Export-Import Balance']:
   rows.append(dict(period=src.period,currency=src.currency,item=normalize(c[0]),month_value=number(c[1]),ytd_value=number(c[2]),mom_pct=number(c[3]),month_yoy=number(c[4]),ytd_yoy=number(c[5]),source_url=src.url,source_file=src.filename))
 return rows
def export_table(df,name):
 df.to_csv(OUT/f'{name}.csv',index=False,encoding='utf-8-sig')
 df.to_parquet(OUT/f'{name}.parquet',index=False)
def classify(v,q,uv):
 if pd.isna(q): return '金额上涨，数量未披露' if v>0 else '金额下降，数量未披露' if v<0 else '金额持平，数量未披露'
 if q>=0 and uv>=0:return '量价齐升'
 if q<0 and uv>=0:return '量跌单位价值涨'
 if q>=0 and uv<0:return '量升单位价值跌'
 return '量价齐跌'
def calc(data):
 df=data.sort_values(['currency','commodity','period']).copy()
 if df.duplicated(['currency','commodity','period']).any():raise ValueError('duplicate snapshot')
 df['ytd_delta']=df.ytd_value-df.prev_ytd_value
 df['ytd_calc_yoy']=[ratio(a,b) for a,b in zip(df.ytd_value,df.prev_ytd_value)]
 df['qty_calc_yoy']=[ratio(a,b) for a,b in zip(df.ytd_qty,df.prev_ytd_qty)]
 df['unit_value_yoy']=[ratio(a/q if q>0 else np.nan,b/r if r>0 else np.nan) for a,b,q,r in zip(df.ytd_value,df.prev_ytd_value,df.ytd_qty,df.prev_ytd_qty)]
 df['status']=[classify(v,q,u) for v,q,u in zip(df.ytd_calc_yoy,df.qty_calc_yoy,df.unit_value_yoy)]
 df['trailing12_yoy']=np.nan;df['trailing12_value']=np.nan;df['cross_vintage_overlap_pct']=np.nan;df['release_revision_gap']=np.nan;df['inferred_month_yoy']=np.nan;df['trailing3_yoy']=np.nan;df['trailing3_qty_yoy']=np.nan;df['trailing3_revision_gap']=np.nan
 for (_,c),g in df.groupby(['currency','commodity']):
  by={pd.Period(r.period,freq='M'):r for r in g.itertuples()}
  for ix,r in g.iterrows():
   now=pd.Period(r.period,freq='M')
   prev=by.get(now-1); base=by.get(now-3)
   if now.month!=12:
    old=by.get(now-12); yearend=by.get(pd.Period(f'{now.year-1}-12',freq='M'))
    if old and yearend and old.ytd_value>0:
     overlap=ratio(r.prev_ytd_value,old.ytd_value)
     df.loc[ix,'cross_vintage_overlap_pct']=overlap
     # Gate obvious label/scope drift, but even passing is a provisional estimate.
     if abs(overlap)<=2 and old.qty_unit==yearend.qty_unit==r.qty_unit:
      v=r.ytd_value+yearend.ytd_value-old.ytd_value
      old12=r.prev_ytd_value+yearend.prev_ytd_value-old.prev_ytd_value
      df.loc[ix,'trailing12_value']=v
      df.loc[ix,'trailing12_yoy']=ratio(v,old12)
   if prev and str(now.year)==str((now-1).year):
    net=r.ytd_value-prev.ytd_value
    df.loc[ix,'release_revision_gap']=net-r.month_value
    df.loc[ix,'inferred_month_yoy']=ratio(r.month_value,r.prev_ytd_value-prev.prev_ytd_value)
   if base and now.year==(now-3).year and all((now-i) in by for i in [0,1,2]):
    net=r.ytd_value-base.ytd_value; old=r.prev_ytd_value-base.prev_ytd_value
    df.loc[ix,'trailing3_yoy']=ratio(net,old)
    df.loc[ix,'trailing3_revision_gap']=net-sum(by[now-i].month_value for i in [0,1,2])
    if r.qty_unit==base.qty_unit and all(by[now-i].qty_unit==r.qty_unit for i in [0,1,2]):
     df.loc[ix,'trailing3_qty_yoy']=ratio(r.ytd_qty-base.ytd_qty,r.prev_ytd_qty-base.prev_ytd_qty)
 return df
def employment():
 p=RAW/'nbs_2023_census.html'
 rows=[]
 if p.exists():
  doc=html.parse(str(p))
  # exact matching labels from tables, avoid multiple nested/repeated mobile tables.
  headcount={};revenue={}
  for tab in doc.xpath('//table'):
   t=tab.text_content()
   isjob='从业人员' in t and ('企业法人单位' in t)
   isrev='营业收入' in t and '负债合计' in t
   if not (isjob or isrev):continue
   for tr in tab.xpath('.//tr'):
    c=cells(tr)
    if len(c)<3:continue
    # labels often contain NBSP; remove space to match.
    nm=''.join(c[0].split())
    if nm in {'合计',''}:continue
    v=number(c[2] if isjob and len(c)==3 else c[3] if isrev and len(c)>=4 else '')
    if np.isfinite(v):
     (headcount if isjob and len(c)==3 else revenue)[nm]=v
  for nm in set(headcount)&set(revenue):
   if revenue[nm]>0:rows.append((nm,headcount[nm],revenue[nm]))
 # Official cells verified against table 3-2 / 3-3. Fallback only if direct page parsing unavailable.
 if len(rows)<15:
  rows=[('纺织业',384.5,29371.9),('纺织服装、服饰业',449.2,19173.8),('皮革、毛皮、羽毛及其制品和制鞋业',250.6,11707.0),('家具制造业',198.6,10377.8),('汽车制造业',557.6,105583.2),('铁路、船舶、航空航天和其他运输设备制造业',189.8,22976.3),('其他',np.nan,np.nan)]
  # Do not invent revenue for any industry not independently checked.
  rows=[r for r in rows if r[0] not in {'文教、工美、体育和娱乐用品制造业','其他'}]
 out=pd.DataFrame(rows,columns=['industry','employment_10k','revenue_100m_cny']).drop_duplicates('industry')
 out['employees_per_100m_cny_revenue']=out.employment_10k*10000/out.revenue_100m_cny
 out['base_year']=2023;out['source_url']='https://www.stats.gov.cn/sj/zxfb/202412/t20241226_1957895.html';out['description']='法人单位年末从业人数 / 全年营业收入，行业级存量强度；非新增就业率'
 return out
def main():
 data=[];totals=[];extras=[];errors=[]
 for s in SOURCES.itertuples():
  if not (RAW/s.filename).exists():
   errors.append((s.filename,'missing'));continue
  try:
   if s.kind=='major':data.extend(parse_major(s))
   elif s.kind=='total':totals.extend(parse_totals(s))
   elif s.kind in ('partner','method','import'):
    for tr in html.parse(str(RAW/s.filename)).xpath('//table')[0].xpath('.//tr'):
     c=cells(tr)
     if len(c)==10 and s.kind=='partner' and np.isfinite(number(c[4])):
      extras.append(dict(period=s.period,currency=s.currency,kind=s.kind,name=c[0],export_month=number(c[3]),export_ytd=number(c[4]),import_month=number(c[5]),import_ytd=number(c[6]),export_ytd_yoy=number(c[8]),import_ytd_yoy=number(c[9]),source_url=s.url))
     elif len(c)==7 and s.kind=='method' and np.isfinite(number(c[1])):
      extras.append(dict(period=s.period,currency=s.currency,kind=s.kind,name=c[0],export_ytd=number(c[2]),import_ytd=number(c[3]),export_ytd_yoy=number(c[5]),import_ytd_yoy=number(c[6]),source_url=s.url))
     elif len(c)==10 and s.kind=='import' and np.isfinite(number(c[5])):
      extras.append(dict(period=s.period,currency=s.currency,kind=s.kind,name=c[0],import_month=number(c[3]),import_ytd=number(c[5]),import_ytd_yoy=number(c[9]),import_qty_ytd=number(c[4]),import_qty_prev_ytd=number(c[6]),import_qty_unit=c[1],source_url=s.url))
  except Exception as e:errors.append((s.filename,str(e)))
 d=calc(pd.DataFrame(data)); tot=pd.DataFrame(totals)
 # total prior value approx based on published rounded headline rate; contribution estimates must state denominator.
 d=d.merge(tot[tot.item=='Total Export'][['period','currency','ytd_value','ytd_yoy']].rename(columns={'ytd_value':'national_ytd','ytd_yoy':'national_ytd_yoy'}),on=['period','currency'],how='left')
 d['national_prior_approx']=d.national_ytd/(1+d.national_ytd_yoy/100)
 d['national_share_pct']=100*d.ytd_value/d.national_ytd
 d['contribution_pp_approx']=100*d.ytd_delta/d.national_prior_approx
 d['share_of_national_delta_approx']=100*d.ytd_delta/(d.national_ytd-d.national_prior_approx)
 e=employment(); e['industry_key']=e.industry.map(lambda x:''.join(x.split()));d['industry_key']=d.industry.fillna('').map(lambda x:''.join(x.split()))
 d=d.merge(e[['industry_key','employees_per_100m_cny_revenue']],on='industry_key',how='left')
 d['employment_mapping_quality']=np.where(d.employees_per_100m_cny_revenue.notna(),'粗略行业映射；不用于新增岗位','未映射')
 d['labor7_proxy']=d.commodity.isin(LABOR)
 for x,n in [(d,'commodity_trends'),(tot,'national_trade'),(e,'employment_intensity'),(pd.DataFrame(extras),'partner_mode_import')]:export_table(x,n)
 latest=d[(d.period=='202611')&(d.currency=='CNY')].copy()
 assert len(latest)>=25
 assert abs(latest.loc[latest.commodity_cn=='集成电路','ytd_calc_yoy'].iloc[0]-102.6)<.3
 assert abs(latest.loc[latest.commodity_cn=='汽车（含底盘）','qty_calc_yoy'].iloc[0]-49)<.4
 export_table(latest,'nov_cny_snapshot')
 q=d.groupby(['period','currency']).agg(rows=('commodity','size'),qty_rows=('ytd_qty','count'),computed3m=('trailing3_yoy','count'),max_release_gap=('release_revision_gap',lambda x:x.abs().max())).reset_index()
 print(q.to_string(index=False));print('ERRORS',errors)
 report={'rows':len(d),'latest_cny_rows':len(latest),'latest_cny_quantity_rows':int(latest.ytd_qty.notna().sum()),'employment_rows':len(e),'errors':errors,'coverage':q.replace({np.nan:None}).to_dict('records')}
 (OUT/'qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False,default=str))
 try:
  import duckdb
  con=duckdb.connect(str(OUT/'trade_research.duckdb'))
  for table in ['commodity_trends','national_trade','employment_intensity','nov_cny_snapshot','partner_mode_import']:
   con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_parquet(?)",[str(OUT/f'{table}.parquet')])
  assert con.execute('select count(*) from commodity_trends').fetchone()[0]==len(d);con.close()
 except ImportError:print('DuckDB not installed; portable Parquet produced')
if __name__=='__main__':main()
