from __future__ import annotations
import json,os,time,urllib.request
def _run_url():
    repo=os.getenv("GITHUB_REPOSITORY",""); rid=os.getenv("GITHUB_RUN_ID","")
    return f"https://github.com/{repo}/actions/runs/{rid}" if repo and rid else "local-run"
def _clean(x,n=140): return " ".join(str(x or "").replace("\n"," ").split())[:n]
def build_success_message(r,run_url=None):
    return "\n".join(["DRY-RUN PASS",f"Lane: {_clean(r.get('lane'),40)} | {_clean(r.get('format'),40)}",f"Topic: {_clean(r.get('topic'),70)}",f"Title: {_clean(r.get('title'),80)}",f"Voice: {_clean(r.get('voice_engine'),40)} | {float(r.get('size_bytes') or 0)/1048576:.1f}MB | {float(r.get('duration') or 0):.1f}s",f"Run: {run_url or _run_url()}"])
def build_failure_message(step,reason,run_url=None):
    return "\n".join(["DRY-RUN FAIL",f"Step: {_clean(step,40)} | Reason: {_clean(reason,160)}",f"Run: {run_url or _run_url()}"])
def send_telegram_message(text,timeout_s=10):
    token=os.getenv("TELEGRAM_BOT_TOKEN","").strip(); chat=os.getenv("TELEGRAM_CHAT_ID","").strip()
    if not token or not chat: print("[notifier] skipped: telegram secret missing"); return False
    payload=json.dumps({"chat_id":chat,"text":str(text).replace("\\n","\n"),"disable_web_page_preview":True}).encode()
    for i in range(3):
        try:
            req=urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",data=payload,headers={"Content-Type":"application/json"},method="POST")
            with urllib.request.urlopen(req,timeout=timeout_s) as r:
                if json.loads(r.read()).get("ok"): return True
        except Exception as e: print("[notifier]",_clean(e,120))
        time.sleep(1.5*(i+1))
    return False
def notify_success(r,run_url=None): return send_telegram_message(build_success_message(r,run_url))
def notify_failure(step,reason,run_url=None): return send_telegram_message(build_failure_message(step,reason,run_url))
