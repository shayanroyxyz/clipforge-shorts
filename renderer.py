from __future__ import annotations
import math,re,shutil,subprocess
from pathlib import Path
CANVAS_W,CANVAS_H,FPS,CLIP_TOP_Y=1080,1920,30,540
def _font():
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
        if Path(p).exists(): return p
    return ""
def _esc(s): return re.sub(r"\s+"," ",str(s or "").replace("\\","\\\\").replace(":","\\:").replace("'","\\'").replace("%","\\%").replace(",","\\,").replace(";","\\;").replace("[","\\[").replace("]","\\]")).strip()
def _wrap(text,n=22):
    lines=[]; cur=""
    for w in str(text).split():
        if cur and len(cur)+1+len(w)>n: lines.append(cur); cur=w
        else: cur=(cur+" "+w).strip()
    if cur: lines.append(cur)
    return lines[:3] or [""]
def _probe(p):
    try:
        r=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height:format=duration","-of","default=noprint_wrappers=1",str(p)],capture_output=True,text=True,timeout=15)
        d={}
        for line in r.stdout.splitlines():
            if "=" in line: k,v=line.split("=",1); d[k]=v
        return float(d.get("duration") or 0),int(d.get("width") or 0),int(d.get("height") or 0)
    except Exception: return 0.0,0,0
def render_short(clip_path,voice_path,hook,words,duration,out_dir=Path("cache/render"),bg_audio_volume=0.06):
    clip,voice=Path(clip_path),Path(voice_path); out_dir=Path(out_dir); out_dir.mkdir(parents=True,exist_ok=True)
    if not shutil.which("ffmpeg"): return {"ok":False,"error":"ffmpeg not found"}
    if not clip.exists(): return {"ok":False,"error":f"clip missing {clip}"}
    if not voice.exists(): return {"ok":False,"error":f"voice missing {voice}"}
    vd,_,_=_probe(voice); total=vd or float(duration or 0)
    if total<=0.5: return {"ok":False,"error":"invalid duration"}
    cd,cw,ch=_probe(clip); vertical=ch>cw>0
    loops=max(1,math.ceil((total+2)/max(1,cd or 10))); concat=out_dir/"concat.txt"
    concat.write_text("\n".join([f"file '{clip.resolve()}'"]*loops)+"\n")
    font=_font(); fo=f":fontfile='{_esc(font)}'" if font else ""; F=[]
    if vertical:
        F.append(f"[0:v]trim=duration={total+1:.3f},setpts=PTS-STARTPTS,scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:black,fps={FPS},format=rgba[clip_v]"); bottom=CANVAS_H
    else:
        h=max(240,min(900,int(round(CANVAS_W*ch/cw)) if cw and ch else 607))
        # ZERO crop: width-fit only, full landscape frame kept
        F.append(f"[0:v]trim=duration={total+1:.3f},setpts=PTS-STARTPTS,scale={CANVAS_W}:{h}:force_original_aspect_ratio=decrease,setsar=1,fps={FPS},format=rgba[clip_v]"); bottom=CLIP_TOP_Y+h
    F.append(f"color=c=black:s={CANVAS_W}x{CANVAS_H}:r={FPS}:d={total:.3f},format=rgba[canvas]")
    F.append("[canvas][clip_v]overlay=0:0:shortest=1[v1]" if vertical else f"[canvas][clip_v]overlay=0:{CLIP_TOP_Y}:shortest=1[v1]")
    hl=_wrap(hook); boxh=54*len(hl)+28; boxy=max(70,(CLIP_TOP_Y-boxh)//2)
    F.append(f"[v1]drawbox=x=40:y={boxy}:w={CANVAS_W-80}:h={boxh}:color=black@0.65:t=fill[vhb]"); cur="vhb"
    for i,line in enumerate(hl):
        F.append(f"[{cur}]drawtext=text='{_esc(line)}'{fo}:fontcolor=white:fontsize=44:borderw=3:bordercolor=black:x=(w-text_w)/2:y={boxy+14+i*54}[vh{i}]"); cur=f"vh{i}"
    ws=[w for w in (words or []) if isinstance(w,dict) and w.get("word")]
    if not ws: ws=[{"word":t,"start":i*total/max(1,len(hook.split())),"end":(i+1)*total/max(1,len(hook.split()))} for i,t in enumerate(hook.split())]
    capy=min(CANVAS_H-220,max(bottom+42,CLIP_TOP_Y+660))
    if capy+110>CANVAS_H-40: capy=CANVAS_H-150
    F.append(f"[{cur}]drawbox=x=50:y={capy}:w={CANVAS_W-100}:h=110:color=black@0.55:t=fill[vcb]"); cur="vcb"
    for ci in range(0,len(ws),3):
        grp=ws[ci:ci+3]; phrase=" ".join(w["word"] for w in grp); st=float(grp[0]["start"]); en=float(grp[-1]["end"])
        if ci+3<len(ws): en=max(en,float(ws[ci+3]["start"]))
        tmp=f"tmp_base_{ci}"; nxt=f"v_chunk_{ci}"
        F.append(f"[{cur}]drawtext=text='{_esc(phrase)}'{fo}:fontcolor=white:fontsize=56:borderw=4:bordercolor=black:x=(w-text_w)/2:y={capy+24}:enable='between(t,{st:.3f},{en:.3f})'[{tmp}]")
        sub=tmp; cursor=0
        for wi,w in enumerate(grp):
            frac=cursor/max(1,len(phrase)); sn=f"v_w_{ci}_{wi}"
            F.append(f"[{sub}]drawtext=text='{_esc(w['word'])}'{fo}:fontcolor=yellow:fontsize=56:borderw=4:bordercolor=black:x='(w-text_w)*0.5+(({frac:.4f}-0.5)*min(w-140,920))':y={capy+24}:enable='between(t,{float(w['start']):.3f},{float(w['end']):.3f})'[{sn}]")
            sub=sn; cursor+=len(w["word"])+1
        F.append(f"[{sub}]null[{nxt}]"); cur=nxt
    F.append(f"[{cur}]trim=duration={total:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout]")
    mp4=out_dir/"final.mp4"
    def run(audio):
        cmd=["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-i",str(voice),"-filter_complex",";".join(F+[audio]),"-map","[vout]","-map","[aout]","-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p","-r",str(FPS),"-c:a","aac","-b:a","160k","-t",f"{total:.3f}","-movflags","+faststart",str(mp4)]
        return subprocess.run(cmd,capture_output=True,text=True,timeout=240)
    try:
        p=run(f"[1:a]aresample=44100,apad,atrim=duration={total:.3f}[voice_a];[0:a]aresample=44100,volume=0.06,apad,atrim=duration={total:.3f}[bg_a];[voice_a][bg_a]amix=inputs=2:duration=first:weights=1 0.35[aout]")
        if p.returncode!=0 or not mp4.exists(): p=run(f"[1:a]aresample=44100,apad,atrim=duration={total:.3f}[aout]")
    except Exception as e: return {"ok":False,"error":str(e)[:160]}
    if p.returncode!=0 or not mp4.exists():
        lines=[x.strip() for x in p.stderr.splitlines() if x.strip()]; return {"ok":False,"error":lines[-1][:180] if lines else "ffmpeg failed"}
    fd,_,_=_probe(mp4); frames=[]
    for i,t in enumerate([0.05,total/2,max(0.05,total-0.15)],1):
        f=out_dir/f"frame{i}.jpg"; subprocess.run(["ffmpeg","-y","-ss",f"{t:.3f}","-i",str(mp4),"-frames:v","1","-q:v","2",str(f)],capture_output=True,timeout=20); frames.append(str(f) if f.exists() else "")
    return {"ok":True,"mp4_path":str(mp4),"size_bytes":mp4.stat().st_size,"duration":round(fd or total,3),"frame1":frames[0],"frame2":frames[1],"frame3":frames[2]}
