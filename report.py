from pathlib import Path
import html,json,math
import pandas as pd
import numpy as np
from attribution import html_section, write_markdown, report_rows
ROOT=Path(__file__).resolve().parent
D=ROOT/'data/processed';reports=ROOT/'reports';reports.mkdir(exist_ok=True)
df=pd.read_parquet(D/'commodity_trends.parquet')
cny=df.query("period=='202611' and currency=='CNY'").copy()
usd=df.query("period=='202611' and currency=='USD'")[['commodity','trailing3_yoy','trailing3_qty_yoy','trailing12_yoy','trailing3_revision_gap','cross_vintage_overlap_pct']]
d=cny.drop(columns=['trailing3_yoy','trailing3_qty_yoy','trailing12_yoy','trailing3_revision_gap','cross_vintage_overlap_pct']).merge(usd,on='commodity',how='left')
e=pd.read_parquet(D/'employment_intensity.parquet')
t=pd.read_parquet(D/'national_trade.parquet')
x=cny[cny.labor7_proxy]; prev=cny.national_prior_approx.iloc[0]; total=cny.national_ytd.iloc[0]; gain=total-prev
l0=x.prev_ytd_value.sum();l1=x.ytd_value.sum();growth=(l1/l0-1)*100
share0=100*l0/prev;share1=100*l1/total;laborgain=100*(l1-l0)/gain
weighted=(sum(x.ytd_value*x.employees_per_100m_cny_revenue)/sum(x.prev_ytd_value*x.employees_per_100m_cny_revenue)-1)*100
num=lambda v,nd=1: '—' if pd.isna(v) else f'{float(v):,.{nd}f}'
pct=lambda v: '—' if pd.isna(v) else f'{float(v):+.1f}%'
esc=lambda s: html.escape(str(s))
def fmtcell(v,mode='num'):
 if mode=='pct':
  a='neg' if pd.notna(v) and v<0 else 'pos'
  return f'<td class="{a}" data-sort="{v if pd.notna(v) else ""}">{pct(v)}</td>'
 if mode=='num':return f'<td data-sort="{v if pd.notna(v) else ""}">{num(v)}</td>'
 return f'<td>{esc(v) if pd.notna(v) else "—"}</td>'
def bars(rows,col,unit=None,maximum=None):
 maximum=maximum or max(abs(rows[col].dropna()))
 blocks=[]
 for r in rows.itertuples():
  v=getattr(r,col); sign='neg' if v<0 else 'pos'
  w=min(100,abs(v)/maximum*100)
  blocks.append(f'<div class="barrow"><span>{esc(r.commodity_cn)}</span><div class="bartrack"><div class="bar {sign}" style="width:{w:.2f}%"></div></div><b class="{sign}">{num(v) if unit is not None else pct(v)}{unit or ""}</b></div>')
 return ''.join(blocks)
p=d[d.kind=='product'].sort_values('ytd_delta',ascending=False)
bar1=bars(pd.concat([p.head(5),p.tail(5).sort_values('ytd_delta')]),'ytd_delta','亿')
selected=['集成电路','汽车（含底盘）','手机','鞋靴','陶瓷制品','家用电器','稀土矿、金属及化合物','肥料']
q=d[d.qty_calc_yoy.notna()].copy()
# Scatter chart with 17 commodity points; selected labels, accessible tooltips.
def scatter():
 width,height=760,410;left,right,top,bottom=78,34,22,65
 xmin,xmax=-30,60;ymin,ymax=-40,110
 X=lambda v:left+(v-xmin)/(xmax-xmin)*(width-left-right)
 Y=lambda v:top+(ymax-v)/(ymax-ymin)*(height-top-bottom)
 seg=[f'<svg role="img" aria-label="2026年前11个月人民币出口量与单位价值增速散点图" viewBox="0 0 {width} {height}">']
 for xi in [-20,0,20,40,60]:
  seg.append(f'<line x1="{X(xi)}" y1="{top}" x2="{X(xi)}" y2="{Y(ymin)}" stroke="#b7c6cc" stroke-dasharray="4 4"/><text x="{X(xi)}" y="{Y(ymin)+19}" text-anchor="middle">{xi}%</text>')
 for yi in [-40,-20,0,20,40,60,80,100]:
  seg.append(f'<line x1="{left}" y1="{Y(yi)}" x2="{X(xmax)}" y2="{Y(yi)}" stroke="#b7c6cc" stroke-dasharray="4 4"/><text x="{left-9}" y="{Y(yi)+4}" text-anchor="end">{yi}%</text>')
 seg.append(f'<line x1="{X(0)}" y1="{top}" x2="{X(0)}" y2="{Y(ymin)}" stroke="#425e6b" stroke-width="1.5"/><line x1="{left}" y1="{Y(0)}" x2="{X(xmax)}" y2="{Y(0)}" stroke="#425e6b" stroke-width="1.5"/>')
 offsets={'集成电路':(9,-8),'汽车（含底盘）':(-6,-9),'手机':(8,7),'鞋靴':(-7,-12),'陶瓷制品':(8,9),'家用电器':(6,16),'稀土矿、金属及化合物':(8,-6),'肥料':(-8,10)}
 for r in q.itertuples():
  xx,yy=X(r.qty_calc_yoy),Y(r.unit_value_yoy);rr=4+min(11,math.sqrt(r.ytd_value/200))
  if not (xmin<=r.qty_calc_yoy<=xmax and ymin<=r.unit_value_yoy<=ymax): continue
  color='#b5443a' if r.ytd_calc_yoy<0 else '#007a70'
  seg.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="{rr:.2f}" fill="{color}" fill-opacity=".72" stroke="white"><title>{esc(r.commodity_cn)}：数量{pct(r.qty_calc_yoy)}，单位价值{pct(r.unit_value_yoy)}，金额{pct(r.ytd_calc_yoy)}</title></circle>')
  if r.commodity_cn in offsets:
   dx,dy=offsets[r.commodity_cn];seg.append(f'<text class="label" x="{xx+dx}" y="{yy+dy}" text-anchor="{"end" if dx<0 else "start"}">{esc(r.commodity_cn)}</text>')
 seg.append(f'<text x="{width/2}" y="{height-10}" text-anchor="middle">累计数量同比（%）</text><text transform="translate(18 {height/2}) rotate(-90)" text-anchor="middle">累计单位出口价值同比（%）</text></svg>')
 return ''.join(seg)
attr_obj,attr_rows=report_rows(d,'202611')
attr_anchors={r.commodity_cn:i for i,r,_ in attr_rows}
rows=[]
for r in d.sort_values(['kind','ytd_calc_yoy'],ascending=[True,False]).itertuples():
 kind='汇总（存在重叠）' if r.kind=='aggregate' else ('传统七项' if r.labor7_proxy else '其他重点商品')
 content=f'<td><a class="atlink" href="#at-{attr_anchors[r.commodity_cn]}"><b>{esc(r.commodity_cn)}</b></a><small>{esc(kind)}</small></td>'+''.join([fmtcell(r.ytd_value),fmtcell(r.ytd_calc_yoy,'pct'),fmtcell(r.qty_calc_yoy,'pct'),fmtcell(r.unit_value_yoy,'pct'),fmtcell(r.trailing3_yoy,'pct'),fmtcell(r.trailing12_yoy,'pct'),fmtcell(r.ytd_delta),fmtcell(r.employees_per_100m_cny_revenue)])
 rows.append(f'<tr data-group="{esc(kind)}">{content}<td><small>{esc(r.status)}</small></td></tr>')
tab=''.join(rows)
employment_rows=e[e.industry.isin(['纺织服装、服饰业','皮革、毛皮、羽毛及其制品和制鞋业','家具制造业','文教、工美、体育和娱乐用品制造业','橡胶和塑料制品业','纺织业','计算机、通信和其他电子设备制造业','汽车制造业'])].sort_values('employees_per_100m_cny_revenue',ascending=False)
jobs=''.join(f'<div class="barrow jobs"><span>{esc(r.industry)}</span><div class="bartrack"><div class="bar pos" style="width:{r.employees_per_100m_cny_revenue/240*100:.1f}%"></div></div><b>{num(r.employees_per_100m_cny_revenue,0)} 人</b></div>' for r in employment_rows.itertuples())
src=pd.read_csv(ROOT/'data/source_urls.csv',dtype=str); qa=json.loads((D/'qa.json').read_text())
links=''.join(f'<li><a href="{esc(r.url)}">{esc(r.period)} · {esc(r.currency)} · {esc(r.kind)}</a> <small>{esc(r.filename)}</small></li>' for r in src.itertuples())
css="""*{box-sizing:border-box}body{margin:0;font:15px/1.7 -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;background:#f1f4f3;color:#182c34}main{max-width:1230px;margin:auto;padding:36px 40px 60px;background:#fff}header{border-bottom:2px solid #143743;padding-bottom:24px}h1{font-size:36px;line-height:1.25;margin:10px 0}h2{font-size:24px;margin:0 0 12px}h3{font-size:17px}p{margin:8px 0 14px}.tag{letter-spacing:.1em;color:#167468;font-weight:750;font-size:13px}.sub{color:#566d77}.callout{border-left:4px solid #c88c3a;background:#fff5e8;padding:11px 16px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0}.card{padding:16px;background:#edf5f3;border-radius:8px;min-height:115px}.card b{display:block;font-size:27px;color:#126c64}.card span{font-size:13px;color:#48606a}.section{padding:26px 0;border-top:1px solid #d0dce0;margin-top:15px}.barrow{display:grid;grid-template-columns:minmax(140px,30%) 1fr 115px;gap:10px;align-items:center;margin:9px 0}.bartrack{height:13px;background:#e8eeed;border-radius:2px;overflow:hidden}.bar{height:100%;border-radius:2px;background:#16776c}.bar.neg{background:#ba5147}.pos{color:#067568}.neg{color:#ad3a31}.grid{display:grid;grid-template-columns:1fr 1fr;gap:26px}small{display:block;color:#647681;font-size:12px}.tablewrap{overflow-x:auto}.tablewrap table{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap;font-variant-numeric:tabular-nums}th{background:#1c4653;color:white;position:sticky;top:0;cursor:pointer;text-align:left;padding:10px}td{padding:9px;border-bottom:1px solid #dde5e6;text-align:right}td:first-child,td:last-child{text-align:left}tr:nth-child(even){background:#f6f9f8}a{color:#086d65}input,select{padding:8px 10px;border:1px solid #a9bbc0;border-radius:5px;font:inherit;background:#fff;color:#223740}svg{width:100%;background:#f8faf9;border-radius:8px}svg text{font-size:12px;fill:#455d66}svg .label{font-size:11px;font-weight:600;fill:#233b43;paint-order:stroke;stroke:white;stroke-width:3px;stroke-linejoin:round}.facts{border-top:1px solid #d7dfe0;padding-top:8px}.jobs{grid-template-columns:minmax(180px,40%) 1fr 75px}details{background:#f1f5f4;border-radius:7px;padding:12px;margin:12px 0}summary{font-weight:700;cursor:pointer}footer{font-size:12px;color:#536a72}@media(max-width:770px){main{padding:24px 15px}.cards,.grid{grid-template-columns:1fr 1fr}.grid{gap:14px}.barrow{grid-template-columns:minmax(110px,35%) 1fr 85px}h1{font-size:30px}}@media(max-width:480px){.grid,.cards{grid-template-columns:1fr}.card{min-height:auto}}@media print{body{background:white}main{padding:0}.tablewrap{overflow:visible}th{position:static}.section{break-inside:avoid}.tablewrap table{white-space:normal;font-size:10px}}"""
headings=['商品','1–11月金额（亿元）','金额同比 CNY','数量同比','单位价值同比 CNY','近3月同比 USD','近12月同比 USD','金额增量（亿元）','历史行业就业密度','量价状态']
h=''.join(f'<th tabindex="0" data-col="{i}">{v} ↕</th>' for i,v in enumerate(headings))
script="""const tbody=document.querySelector('tbody');let sortDirection=-1;function sortTable(index){const rows=[...tbody.rows];let n=index>0&&index<9;rows.sort((a,b)=>{const x=a.cells[index],y=b.cells[index];if(n){const ax=x.dataset.sort,by=y.dataset.sort;if(ax==='')return 1;if(by==='')return -1;return sortDirection*(Number(ax)-Number(by));}return sortDirection*x.innerText.localeCompare(y.innerText,'zh-CN');});rows.forEach(r=>tbody.appendChild(r));sortDirection*=-1;}document.querySelectorAll('th[data-col]').forEach(x=>{x.onclick=()=>sortTable(+x.dataset.col);x.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();sortTable(+x.dataset.col)}}});function filter(){const q=document.querySelector('#search').value.trim().toLowerCase(),g=document.querySelector('#group').value;let count=0;[...tbody.rows].forEach(r=>{let show=(!q||r.innerText.toLowerCase().includes(q))&&(!g||r.dataset.group===g);r.hidden=!show;if(show)count++});document.querySelector('#count').textContent=count+' 条'}document.querySelector('#search').oninput=filter;document.querySelector('#group').onchange=filter;filter();"""
out=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>中国出口商品与就业传导研究 · 2026年11月</title><style>{css}</style></head><body><main><header><div class="tag">中国贸易结构 · 云端研究 V0.2 · 2026-12-26</div><h1>为什么出口繁荣不一定等于用工繁荣？</h1><p class="sub">基于海关总署真实重点商品量值表、国家统计局第五次经济普查与11月宏观数据。人民币累计口径与美元滚动口径分开；所有计算可在 Parquet / DuckDB 中复现。</p><p class="callout"><b>数据层级：</b>31个海关重点商品表列项（含3项重叠汇总），不是全商品HS6；17项有数量。近3、12个月为不同版本累计差分的美元估算，非官方单月同比。不能直接推算失业率。</p></header>
<div class="cards"><div class="card"><span>2026年1–11月货物出口</span><b>+18.1%</b><small>28.875万亿元，人民币</small></div><div class="card"><span>机电产品出口</span><b>+25.9%</b><small>18.742万亿元，约87%全国名义增量</small></div><div class="card"><span>传统七项出口（表内合算）</span><b>+{growth:.1f}%</b><small>占全国出口 {share0:.1f}% → {share1:.1f}%</small></div><div class="card"><span>制造业PMI从业人员指数</span><b>48.3</b><small>11月景气低于50；城镇调查失业率5.1%</small></div></div>
<section class="section"><h2>01 / 哪些商品贡献最大？</h2><div class="grid"><div><h3>重点商品人民币累计增量（亿元）</h3>{bar1}<small>剔除机电、高新技术、农产品三项汇总，不代表覆盖全部或严格互斥；不得把汇总与子项相加。</small></div><div><h3>两类出口的分化</h3><p>机电产品1–11月增加38,572亿元，约占全国名义出口增量的87.2%；传统七项增加{l1-l0:,.0f}亿元，仅占全国名义出口增量约{laborgain:.1f}%。全国上年同期总额用四舍五入的官方18.1%增速反推，因此贡献是近似值。</p><p>单项中，集成电路贡献约5.4个百分点，计算机及零件约3.0、汽车约1.7。鞋靴、陶瓷、肥料、钢铁、灯具和玩具累计金额下降。</p><p><b>但短期不能一概而论：</b>鞋靴、玩具最近3个月美元额同比约+12.9%、+29.0%，其近12月约−2.6%、+0.2%。陶瓷、肥料近3月及近12月仍负，持续走弱证据更强。不要把累计下降等同于最新月仍下降。</p></div></div></section>
<section class="section"><h2>02 / 量价分解：增长由卖出更多还是单件更贵驱动？</h2>{scatter()}<div class="grid"><div><h3>价格/结构驱动</h3><p>集成电路累计金额+102.6%，数量仅+3.1%，平均单位出口价值+96.5%；手机金额+9.3%，数量−11.1%，单位价值+22.9%。这不等于同规格价格上涨，也不等于国产增加值翻倍。</p></div><div><h3>数量驱动</h3><p>汽车累计出口金额+45.6%、数量+49.0%、单位价值−2.3%；家电金额+6.1%、数量+8.2%、单位价值−1.9%。陶瓷金额−29.4%、数量−2.1%、单位价值−28.0%，主要体现单位价值压力。</p></div></div><p class="sub">单位价值变化 = (当期金额/当期数量)/(上年同期金额/上年同期数量)−1。图中气泡随出口规模变化；宽商品组的规格、品种、市场结构均可能改变均价。无可比数量不作量价拆解。</p></section>
<section class="section"><h2>03 / 全部重点商品趋势明细</h2><p>点击表头排序，或搜索单项。人民币当期累计与美元近3/12月不能当同币种加速度直接作差。单位价值计算使用同一行法定计量单位。</p><div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px"><input id="search" placeholder="商品或状态关键词" aria-label="搜索商品"><select id="group" aria-label="类别"><option value="">全部</option><option>传统七项</option><option>其他重点商品</option><option>汇总（存在重叠）</option></select><span id="count"></span></div><div class="tablewrap"><table><thead><tr>{h}</tr></thead><tbody>{tab}</tbody></table></div><small>就业密度单位：2023年末同行业法人单位从业人数 / 2023年全年营业收入（人/亿元）；仅粗略映射。近12月医药品未通过跨年份标签一致性检查，不填补。</small></section>
{html_section(d,"202611")}
<section class="section"><h2>04 / 就业传导：传统产业的单位收入用工更密集</h2>{jobs}<p><b>传统七项固定就业密度加权出口金额指数同比约+{weighted:.1f}%</b>（未加权金额+{growth:.1f}%）。这只是以2023年行业收入就业密度和上年出口额为权重的研究代理，用于描述传统部门订单金额对用工暴露的结构分化。不是岗位存量、实际新增就业或失业率预测。</p><p>同为一亿元营业收入，服装行业平均约234名在岗人员、电子设备约66名、汽车约53名。真正的就业传导还要分解国产增加值、供应链上游岗位、劳动生产率、工时和国内订单。</p><p>11月规模以上工业出口交货值同比18.6%，工业增加值实际增4.6%，制造业PMI从业人员48.3、城镇调查失业率5.1%。与出口强劲并存，支持继续检验“出口结构与用工景气分化”，但不能认定因果，也不能把城镇失业率等同于制造业就业率。</p></section>
<section class="section"><h2>05 / 数据、计算与可复现性</h2><p>原始 HTML 已存档并记录 SHA256。共{len(df)}条商品-月份-币种快照，31个最新人民币列项，{int(cny.ytd_qty.notna().sum())}个数量可用；美元近3个月31项、近12个月{int(usd.trailing12_yoy.notna().sum())}项。另保存分贸易伙伴、贸易方式和进口数据，尚未建立商品×国家×贸易方式交叉表。</p><p>三个月同比按2026年11月和8月累计出口差额分别计算本期及2025年同期，记录不同发布版本累计差与当月合计的偏离。十二个月采用2025年12月全年累计、2025年11月累计及2026年11月同表续接，并检查旧、新版本上年累计差异不超过2%，属于初步跨版本估计；2025英文标签别名保留可审计，医药品口径变化排除。所有金额、数量和币种保留原表单位。</p><p>31行包括父级与子级，禁止将全表加总作为全国出口。传统七项按海关表中的服装、纺织、鞋、箱包、家具、塑料、玩具合算，得到3.79456万亿元，与海关发布3.79万亿元相符。跨币种数值不直接相加。原表数量单位不一致，绝对数量不跨行汇总。</p><details><summary>数据接口及后续缺口</summary><ul><li>海关在线HS6统计站在云端请求返回503、浏览器HTTP2错误；UN Comtrade公开预览最新月份返回空，历史试探429，未进行规避或连续抓取。当前版本使用海关官方英文初步表，不代表2017以来全量库。</li><li>下一步：获取可用的正式HS6月度数据、保留修订版本；按UN官方HS↔ISIC/CPC对应表及中国行业分类构建多映射权重和覆盖率；引入国内投入产出矩阵或 OECD TiM/TiVA，做国内增加值及上下游就业估计；保持就业/利润/产量验证分离。</li><li>严格样本外：先冻结趋势规则与各行业权重，再使用后来发布日期数据测试就业相关性，控制国内需求、价格、自动化、季节性及汇率。暂不做因果性回归、不输出精确失业率预测。</li></ul></details><details><summary>来源清单（官方原表）</summary><ul>{links}<li><a href="https://www.stats.gov.cn/sj/zxfb/202612/t20261215_1966083.html">11月工业产量及出口交货值</a></li><li><a href="https://www.stats.gov.cn/sj/zxfb/202611/t20261130_1965955.html">11月制造业PMI</a></li><li><a href="https://www.stats.gov.cn/sj/sjjd/202612/t20261215_1966094.html">11月就业数据</a></li><li><a href="https://www.oecd.org/en/data/datasets/trade-in-employment.html">OECD Trade in Employment（后续模型来源，未用于本期就业估计）</a></li></ul></details></section>
<footer>研究用途 · V0.2 · 2026-12-26 · 数据与计算单独归档，未作投资交易建议。</footer></main><script>{script}</script></body></html>'''
(reports/'中国出口与就业传导研究_2026年11月_v0.2_逐项原因.html').write_text(out,encoding='utf-8')
write_markdown(d,'202611',reports/'commodity_attribution_202611.md')
print('written report',len(out),'chars')
