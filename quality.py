"""Score observed responses without running generated code. Keep strict and semantic metrics separate."""
import ast, json, statistics, re, sys, hashlib
from pathlib import Path
from collections import defaultdict, Counter
from examine import LOG,aggregate,distribution

def codecheck(content):
    # Reject anything outside the two complete, inspected Python functions.
    if content.startswith('\x60\x60\x60') and content.endswith('\x60\x60\x60'):
        content=content.split('\n',1)[-1][:-3].strip()
    known=["def dedup(xs):\n return list(dict.fromkeys(xs))",
           "def dedup(xs):\n seen=set()\n out=[]\n for x in xs:\n  if x not in seen:\n   seen.add(x)\n   out.append(x)\n return out"]
    try:
        return ast.dump(ast.parse(content)) in [ast.dump(ast.parse(x)) for x in known]
    except SyntaxError:return False

def check(rec):
    s=rec["content"].strip()
    t=rec['case']
    out={'final':rec['finish'] in ('stop','tool_calls'),'usage':bool(rec['usage'] and rec['usage']['completion_tokens']==rec['generated'])}
    if t=='code':out['reviewed_ast']=codecheck(s)
    if t=='reason':
        out['bare_correct']=s=='32'
        out['first_line_correct']=s.split('\n',1)[0].strip('* \x60')=='32'
        out['integer_only_after_formatting']=bool(rec['ok'])
    if t in ('json','step2'):
        try:
            expected={"service":"Tide","total":10} if t=='json' else {"status":"ready","packages":4}
            out['raw_json']=json.loads(s)==expected
        except ValueError:out['raw_json']=False
        out['after_formatting']=bool(rec['ok'])
    if t=='tool':out['function_and_args']=bool(rec['ok']) and rec['finish']=='tool_calls'
    if t in ('extract','long'):
        out['exact']=s=='ORCHID'
        out['identifier_only_after_formatting']=bool(rec['ok'])
        out['identifier_with_optional_label']=s.strip("*\x60 ").strip() in ('ORCHID','FINAL ORCHID')
    if t in ('turn','report'):out['number_after_formatting']=bool(rec['ok'])
    if t=='daily-reason':out['mentions_28_and_27']=all(re.search(r'\b'+x+r'\b',s) for x in ('28','27'))
    if t=='daily-code':out['code_and_asserts']='def ' in s and s.count('assert ')>=3
    return out

def assess(label):
    plan=json.loads((LOG/(label+'-plan.json')).read_text())
    rows=defaultdict(list)
    repeat=defaultdict(list)
    models=defaultdict(set)
    for name,arm in plan['plan']:
        p=LOG/name
        h=json.loads((p/'info.json').read_text())['engine_sha256']
        models[arm].add(h)
        data=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()]
        assert data[0]['case']=='warm'
        assert [x['case'] for x in data[1:]]==plan['args']['cases'].split(',')
        for d in data[1:]:
            rows[arm].append(d)
            repeat[arm,d['case']].append(d['raw_hash'])
        if 'release+split' in arm:
            log=(p/'engine.log').read_text(errors="replace")
            assert 'LocalAI PLE split active' in log and 'failed data or I/O' not in log
    result={}
    for arm,a in rows.items():
        bycase={}
        for case in sorted({d['case'] for d in a}):
            values=[d for d in a if d['case']==case]
            marks=[check(d) for d in values]
            bycase[case]=dict(count=len(values),**{k:sum(bool(m[k]) for m in marks) for k in marks[0]},
                distinct_streams=len(set(repeat[arm,case])),
                answer_tokens=sum(d['answer_tokens'] for d in values),
                generated=sum(d['generated'] for d in values),
                p50_ms=statistics.median(d['wall_ms'] for d in values),
                speeds=distribution([d['speed'] for d in values]))
        result[arm]=dict(image=sorted(models[arm]),bycase=bycase,overall=aggregate(a),
            completion_counts=dict(Counter(d['finish'] for d in a)),
            distinct_requests=len(set(d['request_hash'] for d in a)),cache_modes=dict(Counter(f"{d['mode']}-{d['slots']}" for d in a)))
    dest=LOG.parent/'evidence'/f'{label}-quality.json'
    dest.write_text(json.dumps(result,indent=2)+'\n')
    print(label)
    for arm,record in result.items():
        print(arm,record['completion_counts'],record['cache_modes'])
        for case,x in record['bycase'].items():print(' ',case,{k:v for k,v in x.items() if isinstance(v,int) and k not in ('answer_tokens','generated')})

if __name__=="__main__":
    for label in sys.argv[1:]:assess(label)
