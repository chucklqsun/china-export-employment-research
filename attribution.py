"""Human-authored evidence and hypotheses, validated and joined to actual release data."""
import json, html, math
from pathlib import Path
from collections import Counter
import pandas as pd
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'/'attribution'
def load_attribution(snapshot,period):
    path=DATA/f'{period}.json'
    obj=json.loads(path.read_text(encoding='utf-8'))
    if obj['period']!=period:raise ValueError('wrong attribution period')
    rows=obj['rows']; keys=[r['commodity_cn'] for r in rows]
    actual=list(snapshot.commodity_cn)
    if len(keys)!=len(set(keys)) or len(actual)!=len(set(actual)) or set(keys)!=set(actual):
        raise ValueError(f'Missing/excess/duplicate attribution: missing {set(actual)-set(keys)}, excess {set(keys)-set(actual)}')
    for r in rows:
        if r['confidence'] not in obj['confidence'] or not all(str(r[k]).strip() for k in ('evidence','analysis','next_check')):
            raise ValueError('incomplete analysis: '+r['commodity_cn'])
        if not r['refs'] or any(k not in obj['sources'] for k in r['refs']):
            raise ValueError('unresolved source')
    return obj
def split_volume_unit_value(row):
    """Symmetric exact decomposition in original monetary units, not a causal estimate."""
    q0,q1,v0,v1=(getattr(row,k) for k in ('prev_ytd_qty','ytd_qty','prev_ytd_value','ytd_value'))
    if any(pd.isna(n) for n in (q0,q1,v0,v1)) or q0<=0 or q1<=0:return None
    p0,p1=v0/q0,v1/q1
    dq=(q1-q0)*(p0+p1)/2;dp=(p1-p0)*(q0+q1)/2
    if not math.isclose(dq+dp,v1-v0,abs_tol=1e-7):raise ValueError('decomposition failed')
    return dq,dp
def pct(v):return '—' if pd.isna(v) else f'{v:+.1f}%'
def num(v):return '—' if pd.isna(v) else f'{v:+,.1f}'
def mechanical(row):
    terms=split_volume_unit_value(row)
    if terms is None:return '该列未披露统一可比数量，无法量价拆分。'
    return f'累计金额增量 {num(row.ytd_delta)}亿元 = 数量变化贡献 {num(terms[0])}亿元 + 单位价值变化贡献 {num(terms[1])}亿元（对称精确分解，非因果）。'
def report_rows(snapshot,period):
    obj=load_attribution(snapshot,period); by={r['commodity_cn']:r for r in obj['rows']}
    ordered=[]
    for i,row in enumerate(snapshot.sort_values(['kind','ytd_delta'],ascending=[True,False]).itertuples()):
        ordered.append((i,row,by[row.commodity_cn]))
    return obj,ordered
def html_section(snapshot,period):
    obj,ordered=report_rows(snapshot,period)
    esc=lambda s:html.escape(str(s))
    cards=[]
    for i,row,r in ordered:
        refs=' · '.join(f'<a href="{esc(obj["sources"][k][1])}" title="{esc(obj["sources"][k][2])}">{esc(obj["sources"][k][0])}</a>' for k in r['refs'])
        cls='up' if row.ytd_calc_yoy>=0 else 'down'
        cards.append(f'<article class="atcard" id="at-{i}" data-c="{esc(row.commodity_cn)}" data-grade="{r["confidence"]}"><h3>{esc(row.commodity_cn)} <span class="atpill {cls}">{pct(row.ytd_calc_yoy)}</span> <span class="grade at-{r["confidence"]}">证据 {r["confidence"]}</span></h3><p class="atmeta">数量 {pct(row.qty_calc_yoy)} ｜ 单位价值 {pct(row.unit_value_yoy)} ｜ 近3月美元 {pct(row.trailing3_yoy)} ｜ 近12月美元 {pct(row.trailing12_yoy)}</p><p><b>量价贡献：</b>{esc(mechanical(row))}</p><p><b>已观察证据：</b>{esc(r["evidence"])}</p><p><b>原因分析：</b>{esc(r["analysis"])}</p><p><b>验证与后续观察：</b>{esc(r["next_check"])}</p><p class="atrefs"><b>来源：</b>{refs}</p></article>')
    n=Counter(r["confidence"] for _,_,r in ordered)
    style="""<style>.atcard{border:1px solid #d9e4e4;border-radius:10px;padding:16px 18px;margin:12px 0;background:#fbfdfc;scroll-margin-top:16px}.atcard h3{margin:0 0 5px;font-size:19px}.atpill,.grade{display:inline-block;font-size:13px;border-radius:5px;padding:3px 8px;margin-left:6px}.atpill.up{color:#096d61;background:#e3f2ee}.atpill.down{color:#b03c33;background:#fce9e6}.grade{color:#fff;background:#3d7784}.at-B{background:#a9782c}.at-C{background:#82656a}.atmeta{font-size:13px;color:#48636b}.atrefs{font-size:12px;overflow-wrap:anywhere}.atcard[hidden]{display:none}.at-toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:12px 0}.atcard p{margin:7px 0}.atlink{color:inherit;text-decoration:underline;text-underline-offset:3px}</style>"""
    js="""<script>function atSearch(){const q=document.querySelector('#attr-search').value.trim().toLowerCase(),g=document.querySelector('#attr-grade').value;let n=0;document.querySelectorAll('.atcard').forEach(el=>{const show=(!g||el.dataset.grade===g)&&(!q||el.innerText.toLowerCase().includes(q));el.hidden=!show;if(show)n++});document.querySelector('#attr-count').textContent=n+' / 31';}document.querySelector('#attr-search').addEventListener('input',atSearch);document.querySelector('#attr-grade').addEventListener('change',atSearch);</script>"""
    title=f'<section class="section" id="attribution"><h2>03B / 每类商品增长或下降的原因分析</h2><p>证据截至 {obj["as_of"]}；{len(ordered)}项逐一覆盖。A={n["A"]}项（直接分项或较强同行业证据）、B={n["B"]}项（可核实旁证）、C={n["C"]}项（机制假设、证据不足）。级别不代表因果已确认。对缺少数量的商品，不把金额变化硬解释为销量。每一项都列出后续证伪或验证所需数据。</p><p class="sub">所有金额增速及贡献以人民币累计口径计算；近3/12月为美元跨版本差分估计。对称量价分解：数量贡献=(Q1−Q0)×(P0+P1)/2；单位价值贡献=(P1−P0)×(Q0+Q1)/2，两项合计等于金额变化。P=V/Q；价格项含产品、市场及汇率结构影响，不能称为纯价格变化。</p><div class="at-toolbar"><input id="attr-search" placeholder="搜索商品、原因、政策" aria-label="搜索原因"><select id="attr-grade" aria-label="证据等级"><option value="">全部证据</option><option value="A">A 较强证据</option><option value="B">B 旁证</option><option value="C">C 待证</option></select><span id="attr-count">{len(ordered)} / {len(ordered)}</span></div>'
    return style+title+''.join(cards)+'</section>'+js
def write_markdown(snapshot,period,out):
    obj,ordered=report_rows(snapshot,period);n=Counter(r["confidence"] for _,_,r in ordered)
    content=[f'# {period[:4]}年{period[4:]}月出口变动原因逐项研究',f'截至{obj["as_of"]}，覆盖{len(ordered)}项；A {n["A"]}、B {n["B"]}、C {n["C"]}。','A：有直接分项或强行业证据；B：政策/行业旁证；C：待验假设。任何级别均不表示因果已识别。人民币累计金额与美元近3、12个月口径分别展示；对称量价分解以亿元为单位。']
    for i,row,r in ordered:
        content.extend([f'## {i+1}. {row.commodity_cn}（{pct(row.ytd_calc_yoy)}，{r["confidence"]}）',
         f'数量 {pct(row.qty_calc_yoy)}；单位价值 {pct(row.unit_value_yoy)}；近3月美元 {pct(row.trailing3_yoy)}；近12月美元 {pct(row.trailing12_yoy)}。',
         f'- **量价：** {mechanical(row)}',
         f'- **已观察证据：** {r["evidence"]}',
         f'- **原因分析：** {r["analysis"]}',
         f'- **验证：** {r["next_check"]}',
         '- **来源：** '+'；'.join(f'[{obj["sources"][k][0]}]({obj["sources"][k][1]})（{obj["sources"][k][2]}）' for k in r['refs'])])
    out.write_text('\n\n'.join(content)+'\n',encoding='utf-8')
