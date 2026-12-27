from __future__ import annotations
import json,os,re,urllib.request
from pathlib import Path
from typing import Any,Dict,List,Optional
from src.topics import FORMATS,LANE_TARGETS,TopicEntry,topics_by_lane,validate_topics,is_forbidden
DEFAULT_STATE_PATH=Path("state/pipeline_state.json"); DEFAULT_CHANNELS_PATH=Path("channels.txt")
ENGINE_CREDIT="Engine credit: clipforge-shorts by shayanroyxyz (https://github.com/shayanroyxyz/clipforge-shorts)"
def load_lane_targets(p=DEFAULT_CHANNELS_PATH):
    t=dict(LANE_TARGETS)
    if Path(p).exists():
        for line in Path(p).read_text(errors="ignore").splitlines():
            m=re.match(r"\s*(Roblox|Minecraft|Fortnite|Facts)\s*[:=]?\s*(\d+)",line,re.I)
            if m: t[m.group(1).capitalize() if m.group(1).lower()!="facts" else "Facts"]=int(m.group(2))
    return t
def _default_state(): return {"last_format":None,"last_topic":None,"recent_topics":[],"lane_counts":{k:0 for k in LANE_TARGETS},"total_planned":0,"used_links":[]}
def load_state(p=DEFAULT_STATE_PATH):
    s=_default_state()
    try:
        d=json.loads(Path(p).read_text()); 
        for k in s:
            if k in d: s[k]=d[k]
    except Exception: pass
    return s
def save_state(s,p=DEFAULT_STATE_PATH):
    Path(p).parent.mkdir(parents=True,exist_ok=True); tmp=Path(str(p)+".tmp"); tmp.write_text(json.dumps(s,indent=2)+"\n"); os.replace(tmp,p)
def choose_lane(targets,counts):
    total=sum(targets.values()) or 1; nxt=sum(counts.get(k,0) for k in targets)+1
    return max([k for k,v in targets.items() if v>0],key=lambda k:(targets[k]/total)*nxt-counts.get(k,0))
def choose_format(entry,last,recent):
    allowed=[f for f in FORMATS if f!=last] or FORMATS
    return allowed[len(recent)%len(allowed)]
def choose_topic(lane,recent,last):
    pool=topics_by_lane(lane); blocked={x.lower() for x in recent[-20:]}
    c=[t for t in pool if t.name.lower() not in blocked] or pool
    return c[len(recent)%len(c)]
def _ai_json(prompt):
    # Gemini first, Groq second. Returns parsed JSON object or None.
    key=os.getenv("GEMINI_API_KEY","").strip()
    if key:
        try:
            model=os.getenv("GEMINI_MODEL","gemini-2.5-flash")
            req=urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",data=json.dumps({"contents":[{"parts":[{"text":prompt}]}]}).encode(),headers={"Content-Type":"application/json"},method="POST")
            with urllib.request.urlopen(req,timeout=15) as r: body=json.loads(r.read())
            return _parse_json(body["candidates"][0]["content"]["parts"][0]["text"])
        except Exception: pass
    key=os.getenv("GROQ_API_KEY","").strip()
    if key:
        try:
            req=urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",data=json.dumps({"model":os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),"messages":[{"role":"user","content":prompt}],"temperature":0.9}).encode(),headers={"Content-Type":"application/json","Authorization":f"Bearer {key}"},method="POST")
            with urllib.request.urlopen(req,timeout=15) as r: body=json.loads(r.read())
            return _parse_json(body["choices"][0]["message"]["content"])
        except Exception: pass
    return None
def _parse_json(text):
    m=re.search(r"\{[\s\S]*\}",text or "")
    if not m: return None
    try: return json.loads(m.group(0))
    except Exception: return None
def generate_topic_ai(lane,fmt,recent):
    """AI invents a FRESH topic. Seed list is not used here."""
    avoid=", ".join(recent[-20:]) or "none"
    prompt=(f"You plan viral US gaming YouTube Shorts. Lane={lane}. Format={fmt}. "
      f"Invent ONE fresh, specific, searchable topic inside this lane only. "
      f"Never GTA or other games. Avoid these recent topics: {avoid}. "
      "Topic must be a real moment/mechanic/secret a gameplay clip can actually show. "
      "Return ONLY JSON: {\"topic\":\"short topic name\",\"search_terms\":\"game name plus 3-5 exact search words for finding matching gameplay\",\"script_lines\":[\"6 to 8 short spoken English lines, line1 hook, last line loops to line1, total 55-80 words\"]}")
    d=_ai_json(prompt)
    if not isinstance(d,dict): return None
    topic=str(d.get("topic") or "").strip(); terms=str(d.get("search_terms") or "").strip()
    lines=[re.sub(r"\s+"," ",str(x)).strip() for x in (d.get("script_lines") or []) if str(x).strip()]
    if not topic or not terms or is_forbidden(topic+" "+terms): return None
    if topic.lower() in {x.lower() for x in recent[-20:]}: return None
    if lane!="Facts" and lane.lower() not in terms.lower(): terms=f"{lane.lower()} {terms}"
    words=sum(len(x.split()) for x in lines)
    if len(lines)<4 or words<40 or words>115: lines=[]
    return TopicEntry(lane,topic,terms,FORMATS[:]),lines
def _template(lane,topic,fmt):
    return [f"Nobody expected {topic} to end like this.",f"Most players rush it and miss the timing.","Watch the setup before the angle shifts.",f"In {lane}, small spacing decides everything.","Wait for the final second.","That is why veterans still get caught.","Watch again if you blinked."]
def plan_next(channels_path=DEFAULT_CHANNELS_PATH,state_path=DEFAULT_STATE_PATH):
    validate_topics(); targets=load_lane_targets(channels_path); state=load_state(state_path)
    lane=choose_lane(targets,state["lane_counts"])
    # format first (rotation), then AI topic for that format; retry AI twice, seed only as last fallback
    fmt=choose_format(None,state.get("last_format"),state.get("recent_topics",[]))
    got=None
    for _ in range(2):
        got=generate_topic_ai(lane,fmt,state.get("recent_topics",[]))
        if got: break
    if got: entry,lines=got; topic_source="ai"
    else: entry=choose_topic(lane,state.get("recent_topics",[]),state.get("last_topic")); lines=[]; topic_source="fallback_seed"
    if not lines: lines=_template(lane,entry.name,fmt)
    query=f"{entry.search_terms} gameplay no commentary"
    title=f"{entry.name.title()} ({fmt}) #Shorts"[:95]
    desc=f"{entry.name} | {lane} ({fmt})\n\nSource & Gameplay Credit: [Add original creator/channel link and clip timestamp here]\n{ENGINE_CREDIT}\n\n#Shorts #{lane} #GamingShorts"
    result={"lane":lane,"topic":entry.name,"format":fmt,"topic_source":topic_source,"script_lines":lines,"hook":lines[0],"title":title,"title_options":[title,f"Why {entry.name.title()} Breaks {lane} #Shorts",f"{lane}: {entry.name.title()} #Shorts"],"description":desc,"tags":["shorts","gaming shorts",lane.lower()],"pinned_comment":f"Be honest, are you clearing {entry.name} on attempt one?","search_query":query,"search_terms":entry.search_terms}
    state["last_format"]=fmt; state["last_topic"]=entry.name
    state["recent_topics"]=(state.get("recent_topics",[])+[entry.name])[-20:]
    state["lane_counts"][lane]=int(state["lane_counts"].get(lane,0))+1
    state["total_planned"]=int(state.get("total_planned",0))+1
    save_state(state,state_path); return result
if __name__=="__main__": print(json.dumps(plan_next(),indent=2))
