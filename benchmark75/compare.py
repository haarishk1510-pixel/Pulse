"""Build standalone comparison from measured acceptance and invoice timestamps."""
import json,csv,bisect
from pathlib import Path
base=Path(__file__).resolve().parent
runs=[]
for folder in [base.parent/'benchmark',base,base.parent/'confirm75']:
    r=folder/'results'
    s=json.loads((r/'summary.json').read_text())
    assert s['integrity']=='PASS'
    start=json.loads((r/'load.jsonl').open().readline())['start']
    with (r/'orders.csv').open() as fp:
        times=sorted(float(row[6])-start for row in list(csv.reader(fp))[1:])
    runs.append([s,[bisect.bisect_right(times,i/10) for i in range(861)]])
def row(label,fn):
    return '<tr><td>'+label+'</td>'+''.join(f'<td>{fn(s):,.2f}</td>' for s,_ in runs)+'</tr>'
table=''.join(row(title,fn) for title,fn in [
('Burst duration (s)',lambda s:s['wall_seconds']),('Completed orders/s',lambda s:s['completed_per_second']),
('First invoice (s)',lambda s:s['first_completion_seconds']),('Median order (s)',lambda s:s['order_seconds']['p50']),
('Order p95 (s)',lambda s:s['order_seconds']['p95']),('HTTP p95 (ms)',lambda s:s['http_ms']['p95']),
('HTTP p99 (ms)',lambda s:s['http_ms']['p99']),('Sampled CPU peak (%)',lambda s:s['peak_cpu_pct']),
('Sampled memory peak (MiB)',lambda s:s['peak_mib']),('Resource sample count',lambda s:s['samples'])])
html="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>PULSE • Burst comparison</title><style>
body{margin:4% auto;width:min(94%,950px);background:#0d1520;color:#f0f5ff;font:16px/1.55 system-ui}h1{font-size:clamp(29px,5vw,50px);line-height:1.1;letter-spacing:-.04em}small,a{color:#6ce6c3}p{color:#bfcbdb}section{background:#151f2e;border:1px solid #2d3d51;padding:20px;border-radius:15px}svg,input,table{width:100%;accent-color:#69dcb8}td,th{padding:10px 5px;text-align:right;border-bottom:1px solid #354254;font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}div{overflow:auto}span{display:inline-block;margin-right:16px}h2{font-size:21px}</style>
<small>PULSE　 /　 PHASE 7.5　 •　 LOCAL PERFORMANCE TEST</small>
<h1>10,000 orders from checkout to invoice</h1>
<p>Each run used six HTTP clients, the same three workers and fresh databases. All 30,000 orders reconciled across the three runs. Each run also returned the original IDs for 100 repeat submissions.</p>
<section><b>Cumulative invoices recorded</b><svg viewBox="0 0 860 235" id="chart"></svg>
<label id="time" for="slider"></label><input id="slider" type=range min=0 max=860 value=240><div id="counts"></div></section>
<h2>Measured results</h2><div><table><tr><th>Metric</th><th>Phase 7</th><th>Optimized</th><th>Repeat</th></tr>TABLE</table></div>
<p>Order latency includes queueing and worker replies. HTTP latency ends at checkout acceptance. CPU is summed across six benchmark containers, where 100% equals one logical CPU. Shorter runs had fewer samples, so resource peaks are approximate.</p>
<p>Each run was a local burst of approved payments. Repeating this test measures consistency for this workload. It does not establish sustained capacity.</p>
<a href="results/summary.json">First run data</a> · <a href="../confirm75/results/summary.json">Repeat data</a>
<script>
const runs=SERIES,colors=['#ffbf84','#70ebc7','#a0aaff'],names=['Phase 7','Optimized','Repeat']
const el=id=>document.getElementById(id)
el('chart').innerHTML=[0,5000,10000].map(n=>`<path stroke="#38495d" d="M68 ${210-n*.019}H850"/><text x="1" y="${215-n*.019}" fill="#bdcadb">${n}</text>`).join('')+runs.map((r,i)=>`<polyline stroke="${colors[i]}" fill="none" stroke-width="3" points="${r.map((v,j)=>(68+j*782/860)+','+(210-v*.019)).join(' ')}"/>`).join('')+'<path id="mark" stroke="white" d="M0 10V220"/>'
el('slider').oninput=()=>{let t=+el('slider').value;el('mark').setAttribute('transform','translate('+(68+t*782/860)+' 0)');el('time').textContent=t/10+' seconds from start';el('counts').innerHTML=runs.map((r,i)=>`<span style="color:${colors[i]}">${names[i]} · ${r[t].toLocaleString()}</span>`).join('')}
el('slider').oninput()
</script></html>"""
(base/'comparison.html').write_text(html.replace('TABLE',table).replace('SERIES',json.dumps([a for _,a in runs])))
