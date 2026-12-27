from __future__ import annotations
import asyncio,json,os,re,shutil,subprocess,wave
from pathlib import Path
BASE_SPEED=1.05
def _dur(p):
    try:
        with wave.open(str(p),"rb") as w: return w.getnframes()/float(w.getframerate() or 24000)
    except Exception: return 0.0
def _silence(p,sec=0.14):
    p.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(p),"wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\x00\x00"*int(sec*24000))
def _to_wav(src,dst):
    if not shutil.which("ffmpeg"): return False
    p=subprocess.run(["ffmpeg","-y","-i",str(src),"-ac","1","-ar","24000","-sample_fmt","s16",str(dst)],capture_output=True,text=True,timeout=30)
    return p.returncode==0 and dst.exists()
def _kokoro_batch(lines,temp,speed,cache):
    # Kokoro pipeline loaded ONCE for all lines
    cache.mkdir(parents=True,exist_ok=True); os.environ.setdefault("HF_HOME",str(cache))
    lj=temp/"lines.json"; mf=temp/"out.json"; lj.write_text(json.dumps(lines))
    helper=("import json,sys,numpy as np,soundfile as sf\nfrom pathlib import Path\n"
    "lines=json.loads(Path(sys.argv[1]).read_text()); speed=float(sys.argv[3]); out=Path(sys.argv[4])\n"
    "from kokoro import KPipeline\npipe=KPipeline(lang_code='a')\nres=[]\n"
    "for i,text in enumerate(lines):\n parts=[]\n for r in pipe(text,voice='am_michael',speed=speed):\n  a=getattr(r,'audio',None)\n  if a is not None: parts.append(np.asarray(a.detach().cpu().numpy() if hasattr(a,'detach') else a,dtype=np.float32).reshape(-1))\n"
    " if not parts: sys.exit(2)\n p=out/f'kokoro_{i:02d}.wav'; sf.write(str(p),np.concatenate(parts),24000); res.append(str(p))\n"
    "Path(sys.argv[2]).write_text(json.dumps(res))\n")
    try: p=subprocess.run(["python3","-c",helper,str(lj),str(mf),str(speed),str(temp)],capture_output=True,text=True,timeout=180)
    except Exception as e: return None,str(e)[:80]
    if p.returncode!=0 or not mf.exists():
        e=(p.stderr or "kokoro_unavailable").strip().splitlines(); return None,(e[-1][:80] if e else "kokoro_unavailable")
    return [Path(x) for x in json.loads(mf.read_text())],"ok"
def _edge(text,out,speed):
    try:
        import edge_tts
        mp3=out.with_suffix(".mp3")
        asyncio.run(asyncio.wait_for(edge_tts.Communicate(text=text,voice="en-US-AndrewMultilingualNeural",rate=f"{int(round((speed-1)*100)):+d}%").save(str(mp3)),timeout=20))
        return _to_wav(mp3,out)
    except Exception: return False
def _pass(lines,speed,out_dir,cache):
    temp=out_dir/f"parts_{speed:.2f}".replace(".","_"); temp.mkdir(parents=True,exist_ok=True)
    pause=temp/"breath.wav"; _silence(pause)
    kok,err=_kokoro_batch(lines,temp,speed,cache); engine,voice=("kokoro","am_michael") if kok else ("edge_tts","en-US-AndrewMultilingualNeural")
    wavs=[]
    for i,line in enumerate(lines):
        dst=temp/f"line_{i:02d}.wav"
        if kok and i<len(kok):
            if not _to_wav(kok[i],dst): dst=kok[i]
        elif not _edge(line,dst,speed):
            _silence(dst,max(1.2,len(line.split())*0.35)); engine,voice="silence_fallback","none"
        wavs.append(dst)
    merged=out_dir/"narration.wav"; lst=temp/"concat.txt"; rows=[]
    for i,w in enumerate(wavs):
        rows.append(f"file '{w.resolve()}'")
        if i<len(wavs)-1: rows.append(f"file '{pause.resolve()}'")
    lst.write_text("\n".join(rows)+"\n")
    if shutil.which("ffmpeg"): subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(lst),"-c","copy",str(merged)],capture_output=True,timeout=30)
    if not merged.exists(): merged=wavs[0]
    words=[]; cur=0.0
    for line,w in zip(lines,wavs):
        d=_dur(w) or 1.0; toks=line.split(); step=d/max(1,len(toks))
        for j,t in enumerate(toks): words.append({"word":t,"start":round(cur+j*step,3),"end":round(cur+(j+1)*step,3)})
        cur+=d+0.14
    return engine,voice,merged,_dur(merged) or cur,words,("" if kok else err)
def synthesize_voice(script_lines,out_dir=Path("cache/voice"),cache_dir=Path("cache/models/kokoro")):
    lines=[re.sub(r"\s+"," ",str(x)).strip() for x in script_lines if str(x).strip()] or ["Watch this play."]
    speed=BASE_SPEED; engine,voice,path,dur,words,err=_pass(lines,speed,Path(out_dir),Path(cache_dir))
    if dur<22 or dur>32:
        adj=min(1.35,max(0.82,round(speed*(dur/27),2)))
        if abs(adj-speed)>=0.03: engine,voice,path,dur,words,err=_pass(lines,adj,Path(out_dir),Path(cache_dir)); speed=adj
    return {"ok":Path(path).exists(),"engine":engine,"voice":voice,"speed":speed,"audio_path":str(path),"duration":round(dur,3),"words":words,"error":err}
