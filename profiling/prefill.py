"""Summarize Strata CUDA event data. Overlap and host intervals stay separate."""
import re
import sys
import json
from pathlib import Path
from collections import Counter

root=Path(__file__).resolve().parents[1]
phase_line=re.compile(r'^strata prefill timing: (\d+) tokens, GPU timeline ([.\d]+) ms, wall ([.\d]+) ms, host staging ([.\d]+) ms:(.*)')
phase=re.compile(r'\s*(.*?) ([0-9.]+) \(([0-9.]+)%\)')
host=re.compile(r'^strata prefill timing: host: chunk setup .*? ([.\d]+) ms, waiting .*? ([.\d]+) ms, after .*? ([.\d]+) ms, PLE ([.\d]+) ms')
request=re.compile(r'^strata serve: prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms .*?, (\d+) generated in (\d+) ms')
def parse(log):
    result=[]
    spans=[]
    for line in log.splitlines():
        p=phase_line.match(line)
        if p:
            phases={name:float(ms) for name,ms,pct in phase.findall(p[5])}
            if not phases or abs(sum(phases.values())-float(p[2]))>len(phases)+2:
                raise ValueError(f'Unrecognized phase data {p[5]}')
            spans.append(dict(tokens=int(p[1]),gpu_ms=float(p[2]),wall_ms=float(p[3]),host_staging_ms=float(p[4]),phases_ms=phases))
        h=host.match(line)
        if h and spans:
            spans[-1].update(host_setup_ms=float(h[1]),host_wait_ms=float(h[2]),host_after_ms=float(h[3]),host_ple_ms=float(h[4]))
        m=request.match(line)
        if not m:continue
        row=dict(zip(('prompt','reuse','read','prefill_ms','generated','decode_ms'),map(int,m.groups())))
        row['chunks']=spans
        row['gpu_ms']=sum(q['gpu_ms'] for q in spans)
        combined=Counter()
        for q in spans:combined.update(q['phases_ms'])
        row['phase_percent']={k:round(100*v/row['gpu_ms'],3) for k,v in combined.most_common()} if row['gpu_ms'] else {}
        result.append(row)
        spans=[]
    if spans or not any(x['gpu_ms'] for x in result):raise ValueError('Missing prefill data or incomplete request')
    return result

if __name__=='__main__':
    label=sys.argv[1]
    plan=json.loads((root/'logs'/f'{label}-plan.json').read_text())
    out={}
    for name,arm in plan['plan']:
        p=root/'logs'/name
        rows=parse((p/'engine.log').read_text(errors='replace'))
        metrics=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()]
        if [x['prompt'] for x in rows]!=[x['prompt'] for x in metrics]:
            raise ValueError('Prompt alignment mismatch')
        for r,m in zip(rows,metrics):
            r['case']=m['case']
            print(name,m['case'],r['prompt'],r['reuse'],r['prefill_ms'],r['gpu_ms'],list(r['phase_percent'].items())[:6])
        out[name]=rows
    (root/'evidence'/f'{label}-prefill.json').write_text(json.dumps(out,indent=2)+'\n')
