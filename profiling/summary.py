from pathlib import Path
import numpy as np
import re, json,sys
root=Path(__file__).resolve().parents[1]/"logs"
def report(d):
    w=np.genfromtxt(d/"windows.csv",names=True,delimiter=",")
    text=(d/"engine.log").read_text(errors="ignore")
    skip=[1]+[int(x) for x in re.findall(r'METER GPU req=(\d+)',text)]
    w=w[~np.isin(w["req"],skip)]
    row={"n":len(w),"skip":skip}
    for key in ["host_ms","gather_us","collect_us","issue_us","gpureach_ms","pool_ms","draft_ms","verify_ms","hit","miss","pcie","ple_reads","launch_us","graphs"]:
        v=w[key]
        row[key]=[round(float(x),4) for x in [v.mean(),*np.percentile(v,[50,95,99]),max(v)]]
    for key in ["queue_us","ple_us","submit_us"]:
        row[key+"_per_read"]=round(float(w[key].sum()/max(1,w["ple_reads"].sum())),2)
    row["fraction_over_1ms"]=round(float(w["late_1ms"].sum()/max(1,w["ple_reads"].sum())),4)
    row["corr_host_gather"]=round(float(np.corrcoef(w["host_ms"],w["gather_us"])[0,1]),5)
    row["disk_mib"]=round(float(w["ple_bytes"].sum()/2**20),2)
    row["stage_msec_outside_gather"]=round(float((w["host_ms"]-w["gather_us"]/1000).mean()),4)
    row["read_slow_stage"]=int(((w["late_1ms"]>0)&(w["host_ms"]>=1)).sum())
    row["slow_stage"]=int((w["host_ms"]>=1).sum())
    row["CUPTI"]=re.findall(r'^METER GPU.*$',text,re.M)
    return row
if __name__=="__main__":
    result={name:report(root/name) for name in sys.argv[1:]}
    for k,v in result.items():
        print(k,v['n'],*[str(key)+'='+str(v[key][0] if isinstance(v[key],list) else v[key]) for key in ['host_ms','gather_us','collect_us','issue_us','verify_ms','gpureach_ms','draft_ms','ple_us_per_read','queue_us_per_read','corr_host_gather','slow_stage','read_slow_stage','launch_us']])
    (root/'timers.json').write_text(json.dumps(result,indent=2))

