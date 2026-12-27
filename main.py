from __future__ import annotations
import shutil,sys,wave,array
from pathlib import Path
from src.notifier import notify_failure,notify_success
from src.planner import plan_next
from src.renderer import render_short
from src.sourcer import fetch_clip
from src.voice import synthesize_voice
OUTPUT_DIR=Path("output"); ENGINE_CREDIT="Engine credit: clipforge-shorts by shayanroyxyz (https://github.com/shayanroyxyz/clipforge-shorts)"
def _silent(p):
    if not p.exists() or p.stat().st_size<=44: return True
    try:
        with wave.open(str(p),"rb") as w: frames=w.readframes(min(w.getnframes(),w.getframerate()*30))
        a=array.array("h"); a.frombytes(frames); return not a or max(abs(x) for x in a)<60
    except Exception: return False
def _copy(src,dst):
    if src and Path(src).exists(): dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dst); return str(dst)
    return ""
def _report(out,status,step,reason,plan,source,voice,render,logs):
    out.mkdir(parents=True,exist_ok=True); plan,source,voice,render=plan or {},source or {},voice or {},render or {}
    credit=source.get("credit_line") or "Gameplay credit: pending"
    desc=str(plan.get("description") or "").replace("[Add original creator/channel link and clip timestamp here]",credit)
    if ENGINE_CREDIT not in desc: desc=desc.rstrip()+"\n"+ENGINE_CREDIT+"\n"
    lines=["# Dry-Run Report",f"- Status: {status}",f"- Failed Step: {step or 'none'}",f"- Reason: {reason or 'ok'}",f"- Lane: {plan.get('lane','N/A')}",f"- Format: {plan.get('format','N/A')}",f"- Topic: {plan.get('topic','N/A')}",f"- Topic Source: {plan.get('topic_source','N/A')}",f"- Search Query: {plan.get('search_query','N/A')}",f"- {ENGINE_CREDIT}","","## Source Clip",f"- Platform: {source.get('platform','N/A')}",f"- Creator: {source.get('creator','N/A')}",f"- Original Link: {source.get('original_link','N/A')}",f"- Credit Line: {credit}","","## Voice & Render",f"- Voice Engine: {voice.get('engine','none')} ({voice.get('voice','none')})",f"- Duration: {render.get('duration') or voice.get('duration') or 0}s",f"- MP4 Size Bytes: {render.get('size_bytes') or 0}","","## Script"]
    lines+=[f"{i}. {s}" for i,s in enumerate(plan.get("script_lines") or [],1)]
    lines+=["","## Title Options"]+[f"- {t}" for t in plan.get("title_options") or []]
    lines+=["","## Description","```text",desc.strip(),"```","","## Tags",", ".join(plan.get("tags") or []),"","## Pinned Comment",str(plan.get("pinned_comment","")),"","## Probe Log","```text","\n".join(logs) or "(empty)","```"]
    (out/"report.md").write_text("\n".join(lines)+"\n")
def run_dry_run(output_dir=OUTPUT_DIR):
    output_dir.mkdir(parents=True,exist_ok=True); plan=source=voice=render=None; logs=[]; found=False; last="no clip"
    for attempt in range(1,4):
        try: plan=plan_next()
        except Exception as e:
            reason=f"planner error: {str(e)[:140]}"; _report(output_dir,"FAIL","planner",reason,plan,source,voice,render,logs); notify_failure("planner",reason); print(f"STATUS=FAIL | REASON={reason}"); return 1
        try: source=fetch_clip(plan)
        except Exception as e: source={"mila":False,"reason":f"sourcer exception: {str(e)[:120]}","probe_log":[]}
        logs.append(f"--- ATTEMPT {attempt}: {plan.get('lane')} | {plan.get('topic')} | {plan.get('topic_source')} ---"); logs+=source.get("probe_log") or []
        if source.get("mila"): found=True; break
        last=source.get("reason") or last
    if not found:
        reason=f"after 3 topics: {last}"; _report(output_dir,"FAIL","sourcer",reason,plan,source,voice,render,logs); notify_failure("sourcer",reason); print(f"STATUS=FAIL | REASON={reason}"); return 1
    try: voice=synthesize_voice(plan.get("script_lines") or [])
    except Exception as e: voice={"ok":False,"engine":"none","voice":"none","error":str(e)[:120]}
    vp=Path(voice.get("audio_path") or "")
    if not voice.get("ok") or voice.get("engine")=="silence_fallback" or _silent(vp):
        reason=voice.get("error") or "voice failed or silent"; _report(output_dir,"FAIL","voice",reason,plan,source,voice,render,logs); notify_failure("voice",reason); print(f"STATUS=FAIL | REASON={reason}"); return 1
    _copy(str(vp),output_dir/"narration.wav"); err="render failed"
    for _ in range(2):
        try: render=render_short(source.get("file_path",""),str(vp),plan.get("hook") or plan.get("topic",""),voice.get("words") or [],float(voice.get("duration") or 0))
        except Exception as e: render={"ok":False,"error":str(e)[:120]}
        if render.get("ok") and Path(render.get("mp4_path","")).exists(): break
        err=render.get("error") or err
    if not render.get("ok"):
        _report(output_dir,"FAIL","renderer",err,plan,source,voice,render,logs); notify_failure("renderer",err); print(f"STATUS=FAIL | REASON={err}"); return 1
    out_mp4=output_dir/"final.mp4"; shutil.copy2(render["mp4_path"],out_mp4)
    for i in (1,2,3): _copy(render.get(f"frame{i}",""),output_dir/f"frame{i}.jpg")
    render=dict(render); render.update({"mp4_path":str(out_mp4),"size_bytes":out_mp4.stat().st_size})
    _report(output_dir,"PASS","","ok",plan,source,voice,render,logs)
    notify_success({"lane":plan.get("lane"),"format":plan.get("format"),"topic":plan.get("topic"),"title":plan.get("title"),"voice_engine":f"{voice.get('engine')}:{voice.get('voice')}","size_bytes":render["size_bytes"],"duration":render.get("duration")})
    print(f"STATUS=PASS | MP4={out_mp4} | SIZE={render['size_bytes']} | DURATION={render.get('duration')}"); return 0
if __name__=="__main__": sys.exit(run_dry_run())
