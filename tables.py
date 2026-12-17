"""Reproducible, compact Markdown tables for every fully completed suite listed in the arguments."""
import argparse,json,statistics,math,re
from pathlib import Path
from itertools import product
E=Path(__file__).parent/'evidence'
out=[]
def emit(s=''):out.append(s)
def line(*cells):emit('| '+' | '.join(map(str,cells))+' |')
def head(*cells):
    line(*cells)
    line(*(['---']+['---:']*(len(cells)-1)))
def fm(x,k=2):return f'{x:,.{k}f}' if x is not None else 'n/a'
def exact(a,b):
    # Descriptive paired sign-flip p-value, using per-process log ratios.
    values=[math.log(rb/ra) for ra,rb in zip(a,b)]
    obs=abs(sum(values))
    if len(values)>16:return None
    return sum(abs(sum(k*x for k,x in zip(order,values)))>=obs-1.e-12 for order in product([-1,1],repeat=len(values)))/2**len(values)
def load(label):return json.loads((E/(label+'.json')).read_text())
def short(arm):return {'vendor':'Stock','release+split':'Split'}.get(arm,arm)
emit('# Benchmark tables\n')
emit('Stock refers to the original engine executable. Both sides use the GPU settings active at test time. The process is the sampling unit. A block runs each arm once in seeded order. The next block reverses that order. Each process starts a fresh local server and discards one warmup. Decode includes reasoning. Effective throughput divides generated tokens by elapsed request time. Text throughput counts retokenized answer text only. It excludes tool arguments. A zero is expected on thinking-only workloads.\n')
emit('Request durations include prompt processing and the complete streamed reply. They exclude loading the engine. First event and gap statistics measure client-visible payloads. Server-side speculative bursts can produce several events at essentially the same instant. Device counters are sampled estimates. PCIe includes other GPU users. Read volume is process I/O. RAM is the engine working set and VRAM is device-wide. Peak values are maxima over the measured runs. Deltas are means of paired percentage changes with percentile bootstrap intervals where at least four pairs exist. Lower is better for time and latency. Each table links to all process rows and the larger breakdown. See [method and limitations](../REPRODUCE.md).\n')
cli=argparse.ArgumentParser()
cli.add_argument('labels',nargs='+')
cli.add_argument('--output',default='TABLES.md',help='Markdown filename within evidence')
args=cli.parse_args()
if not re.fullmatch(r'[A-Za-z0-9_-]+\.md',args.output):cli.error('Use a simple Markdown filename')
for label in args.labels:
    if not re.fullmatch(r'[A-Za-z0-9_-]+',label):cli.error('Unexpected label')
    r=load(label);p=r['plan'];arms=p['arms'].split(',')
    emit('## '+label+'\n')
    emit(f"{p['blocks']} blocks · {p['mode']} memory · {p['limit']} token cap · [processes]({label}.csv) · [all metrics]({label}.json)\n")
    head('Arm','Runs','Decode median','Min–max','Variance','Effective median','Text median','Sweep s median','Worst s','First ms¹','Payload p50/95/99 ms')
    for a in arms:
        item=r['arms'][a]; b=item['per_process']['all']; m=lambda k:fm(b[k].get('median'))
        line(short(a),b['decode']['n'],m('decode'),fm(b['decode']['minimum'])+'–'+fm(b['decode']['maximum']),fm(b['decode']['variance']),m('effective'),m('answer_rate'),m('wall_s'),fm(b['wall_s']['maximum']),m('first_ms'),'/'.join(m(k) for k in ('p50','p95','p99')))
    emit('\n¹ Median of the per-process mean first-event latency. The three gap figures are medians of the corresponding per-process percentiles.\n')
    head('Arm','Generated','New prompt','Reused','Prompt t/s','Hit %²','Draft %','RAM MiB','VRAM MiB','Host read MiB³','Hard faults³','GPU %','PCIe RX GiB³','TX GiB³')
    for a in arms:
        item=r['arms'][a]; b=item['per_process']['all'];ps=item['pooled']
        peak=lambda k:fm(b[k].get('maximum'),0)
        med=lambda k:fm(b[k].get('median'),0)
        gib=lambda k:fm(b[k]['median']/1024,1) if b[k] else 'n/a'
        line(short(a),ps['generated'],ps['new'],ps['reused'],fm(ps['prefill'],1),fm(ps['hit']),fm(ps['accepted_pct']),peak('peak_ram_mib'),peak('peak_vram_mib'),med('read_mib'),med('hard_faults'),fm(ps['gpu'],1),gib('rx_mib'),gib('tx_mib'))
    emit('\n² Mean logged request hit rate. The engine counts additional directly fetched experts separately. ³ Median per process. Generated, new and reused counts are pooled totals. Prompt throughput divides newly processed tokens by prefill time, and draft rate pools accepted and offered drafts.\n')
    if len(arms)<=3:
        head('Arm vs first','Paired decode %','Effective %','Wall %','P99 %','Matches incl. reasoning','Same cache slots')
        for a in arms[1:]:
            compare=r['compare'][a];eq=compare['equality']
            def delta(k):
                z=compare['percent_change'][k];ci=z.get('bootstrap_mean_95')
                return fm(z['mean'])+(f' [{fm(ci[0])}, {fm(ci[1])}]' if ci else '')
            line(short(a),delta('decode'),delta('effective'),delta('wall_s'),delta('p99'),f"{eq['raw_hash']}/{eq['n']}",f"{eq['slots']}/{eq['n']}")
        emit()
        if p['blocks']>=4 and len(arms)==2:
            arr=lambda key:[[x[key] for x in r['processes'] if x['arm']==a] for a in arms]
            emit('As a sensitivity check, two-sided sign-flip probabilities on paired log ratios are '+', '.join(k+' '+fm(exact(*arr(k)),4) for k in ('decode','effective','wall_s'))+'. The small samples, reversed order within neighboring pairs and large storage swings limit inference. These are exploratory checks without a multiple-testing adjustment.\n')
        head('Case and arm','Prompt read t/s','Decode t/s','Effective t/s','Wall ms','Worst ms','First ms','Reused','P50/95/99 ms','Draft %')
        for case in p['cases'].split(','):
            for a in arms:
                b=r['arms'][a]['per_process'][case]
                m=lambda k:fm(b[k].get('median'))
                line(f"{case} · {short(a)}",m('prefill'),m('decode'),m('effective'),m('request_ms'),fm(b['request_ms']['maximum']),m('first_ms'),m('reused'),'/'.join(m(k) for k in ('p50','p95','p99')),m('accepted_pct'))
        emit('\nEach case row shows medians except for the worst observed completion time. The larger JSON contains the sample variances, minima and maxima for every reported case.\n')
(E/args.output).write_text('\n'.join(out).rstrip()+'\n',encoding='utf-8')
