from __future__ import annotations
import json,os,re,shutil,subprocess,urllib.parse
from pathlib import Path
ENGINE_CREDIT="Engine credit: clipforge-shorts by shayanroyxyz (https://github.com/shayanroyxyz/clipforge-shorts)"
PLATFORMS=["YouTube","Dailymotion","Vimeo","Rumble","Bilibili","Twitch","Reddit","Streamable"]
FORBIDDEN=("gta","grand theft auto","san andreas","vice city","valorant","warzone","apex legends")
BAD=("facecam","with facecam","webcam","tiktok","capcut","watermark","144p","240p","360p","camrip","reaction")
STOP={"gameplay","commentary","video","clip","shorts","the","and","for","with","roblox","minecraft","fortnite","facts"}
def _tokens(topic,terms):
    out=[]
    for t in re.findall(r"[a-z0-9]+",f"{topic} {terms}".lower()):
        if len(t)>=3 and t not in STOP and not t.isdigit() and t not in out: out.append(t)
    return out
def _game(lane,topic,terms):
    b=f"{lane} {topic} {terms}".lower()
    for g in ("roblox","minecraft","fortnite"):
        if g in b: return g
    return "minecraft"
def _url(platform,q):
    e=urllib.parse.quote_plus(q)
    return {"YouTube":f"ytsearch10:{q}","Dailymotion":f"https://www.dailymotion.com/search/{e}/videos","Vimeo":f"https://vimeo.com/search?q={e}","Rumble":f"https://rumble.com/search/all?q={e}","Bilibili":f"https://search.bilibili.com/all?keyword={e}","Twitch":f"https://www.twitch.tv/search?term={e}&type=videos","Reddit":f"https://www.reddit.com/search/?q={e}&type=video","Streamable":f"https://streamable.com/search?q={e}"}[platform]
def _search(target,timeout_s=12):
    if not shutil.which("yt-dlp"): return []
    try: p=subprocess.run(["yt-dlp","--dump-json","--flat-playlist","--playlist-end","10","--no-warnings","--ignore-errors","--socket-timeout","8",target],capture_output=True,text=True,timeout=timeout_s)
    except Exception: return []
    out=[]
    for line in p.stdout.splitlines():
        try: out.append(json.loads(line))
        except Exception: pass
    return out[:10]
def _used(state_path):
    try: return set(json.loads(Path(state_path).read_text()).get("used_links",[]))
    except Exception: return set()
def _save_used(state_path,link):
    try: d=json.loads(Path(state_path).read_text())
    except Exception: d={}
    u=d.get("used_links",[])
    if link not in u: u.append(link)
    d["used_links"]=u[-1000:]; Path(state_path).parent.mkdir(parents=True,exist_ok=True); Path(state_path).write_text(json.dumps(d,indent=2)+"\n")
def _download(link,dur,out):
    total=float(dur) if isinstance(dur,(int,float)) and dur>0 else 180
    seg=50 if total>=70 else max(20,min(45,total*0.6)); start=max(10,total/2-seg/2) if total>70 else max(0,(total-seg)/2)
    out.parent.mkdir(parents=True,exist_ok=True)
    cmd=["yt-dlp","--no-warnings","--no-playlist","--socket-timeout","12","--download-sections",f"*{start:.1f}-{start+seg:.1f}","--force-keyframes-at-cuts","-f","bv*[height<=1080]+ba/b[height<=1080]/best","--merge-output-format","mp4","-o",str(out),link]
    try: p=subprocess.run(cmd,capture_output=True,text=True,timeout=45)
    except Exception as e: return False,f"{start:.1f}-{start+seg:.1f}s",str(e)[:100]
    cand=out if out.exists() else (list(out.parent.glob(out.stem+".*")) or [None])[0]
    if not cand or cand.stat().st_size<100000:
        err=(p.stderr or "no output").strip().splitlines(); return False,f"{start:.1f}s",(err[-1][:100] if err else "no output")
    if cand!=out: cand.replace(out)
    return True,f"{start:.1f}-{start+seg:.1f}s","downloaded"
def fetch_clip(plan,state_path=Path("state/pipeline_state.json"),cache_dir=Path("cache/clips")):
    lane,topic=plan.get("lane","Roblox"),plan.get("topic",""); terms=plan.get("search_terms") or topic
    game=_game(lane,topic,terms); toks=_tokens(topic,terms); used=_used(state_path); log=[]; last="no matching clip"
    queries=[plan.get("search_query") or f"{terms} gameplay no commentary",f"{terms} gameplay",f"{' '.join(toks[:3])} {game}",f"{game} {toks[0] if toks else ''} gameplay no commentary"]
    for qi,q in enumerate(queries):
        log.append(f"QUERY | {q} | step={qi}")
        for platform in PLATFORMS:
            items=_search(_url(platform,q),12)
            if not items: log.append(f"{platform} | {q} | search_empty_or_failed"); continue
            for idx,o in enumerate(items):
                title=str(o.get("title") or ""); link=str(o.get("webpage_url") or o.get("url") or "")
                if link and not link.startswith("http") and platform=="YouTube": link=f"https://www.youtube.com/watch?v={link}"
                creator=str(o.get("uploader") or o.get("channel") or "Unknown"); dur=o.get("duration"); blob=(title+" "+str(o.get("description") or "")).lower()
                reason=None
                if not link: reason="rejected: missing link"
                elif link in used: reason="rejected: already used"
                elif any(re.search(rf"\b{re.escape(x)}\b",blob) for x in FORBIDDEN): reason="rejected: forbidden game"
                elif any(g in title.lower() and game not in title.lower() for g in ("roblox","minecraft","fortnite") if g!=game): reason="rejected: other game"
                elif toks and not any(t in title.lower() for t in toks): reason="rejected: title missing topic token"
                elif any(m in blob for m in BAD): reason="rejected: bad marker"
                elif isinstance(dur,(int,float)) and (dur<20 or dur>600): reason=f"rejected: duration {dur}"
                if reason: last=reason; log.append(f"{platform} | {title[:70]} | {link} | {reason}"); continue
                out=Path(cache_dir)/f"{game}_{qi}_{platform.lower()}_{idx}.mp4"
                ok,seg,status=_download(link,dur,out); log.append(f"{platform} | {title[:70]} | {link} | {status}")
                if ok:
                    _save_used(state_path,link)
                    return {"mila":True,"reason":"ok","file_path":str(out),"platform":platform,"title":title,"creator":creator,"original_link":link,"credit_line":f"Gameplay credit: {creator} ({platform}) - {link} | {ENGINE_CREDIT}","duration":float(dur or 50),"segment":seg,"probe_log":log}
                last=status
    return {"mila":False,"reason":last[:160],"probe_log":log}
