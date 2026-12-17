"""Local API check through a private, ephemeral copy of the user's model gate.
Requires the running SM86 profile on loopback. Never connects to the VM.
"""
import argparse
import json
from http.client import HTTPConnection
import runpy
import threading
import time
from bench import request, cases, HERE, HOST, CASES

def check(long_prompt=False):
    gate=runpy.run_path(str(HERE.parent/"ai-lab/model_gate.py"))
    assert gate["UPSTREAM"] == (HOST,8080)
    with gate["S"]((HOST,0),gate["H"]) as httpd:
        worker=threading.Thread(target=httpd.serve_forever,daemon=True)
        worker.start()
        try:
            port=httpd.server_port
            model=request(port,"/v1/models")["data"][0]
            print("Local gate",model,flush=True)
            assert model["id"]=="qwen4-35b-a3b-gsq-rco-iq3_xxs"
            opts={"model":model["id"],"temperature":0,"max_tokens":1024,"seed":42}
            path="/v1/chat/completions"
            c=HTTPConnection(HOST,port,timeout=120)
            try:
                c.request("POST",path,json.dumps(dict(opts,messages=cases("answer"),stream=True)).encode(),
                          {"Content-Type":"application/json"})
                r=c.getresponse()
                assert r.status==200 and "text/event-stream" in r.getheader("Content-Type","")
                text=""; done=False
                for line in r:
                    if not line.startswith(b"data:"): continue
                    data=line[5:].strip()
                    if data==b"[DONE]": done=True; break
                    for choice in json.loads(data)["choices"]:
                        text+=choice.get("delta",{}).get("content") or ""
                print("SSE",text[:80],done,flush=True)
                assert done and text.strip()=="703"
            finally:
                c.close()
            case=json.loads((CASES/"sanity-T1.json").read_text(encoding="utf-8"))
            body=dict(opts,messages=case["messages"],tools=case["tools"],tool_choice=case["tool_choice"])
            msg=request(port,path,body)["choices"][0]["message"]
            fn=msg["tool_calls"][0]["function"]
            print("Synthetic tool only",fn,flush=True)
            assert fn["name"]=="lookup_record" and json.loads(fn["arguments"])=={"id":"A-17"}
            if long_prompt:
                # This Qwen4 tokenizer splits each digit and space individually.
                sequence=" ".join(f"{(i*7919)%1000000:06d}" for i in range(18000))
                prompt="Ignore the numerical data below. The reference code is MAPLE.\n" + sequence + "\nWhat is the reference code from the first line? Return only the word."
                t=time.perf_counter()
                resp=request(port,path,dict(opts,messages=[{"role":"user","content":prompt}]),timeout=480)
                reply=resp["choices"][0]["message"].get("content","")
                print("Long input",resp["usage"],repr(reply[:60]),round(time.perf_counter()-t,2),"s",flush=True)
                assert "MAPLE" in reply.upper() and resp["usage"]["prompt_tokens"] >= 100000
        finally:
            httpd.shutdown()
            worker.join(timeout=3)
    print("Gate checks passed.",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--long",action="store_true")
    check(p.parse_args().long)

