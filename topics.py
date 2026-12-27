from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List
FORMATS=["Story","Ranking Top 3","Fact/Secret","Challenge/Guess","Mistake","Versus A vs B","POV/What If","99% vs 1%"]
LANE_TARGETS={"Roblox":45,"Minecraft":30,"Fortnite":15,"Facts":10}
FORBIDDEN=("gta","grand theft auto","san andreas","vice city")
@dataclass(frozen=True)
class TopicEntry:
    lane:str; name:str; search_terms:str; formats:List[str]
# Fallback seeds ONLY, used when AI topic generation fails. Normal run: AI invents topic.
_SEEDS={
 "Roblox":[("Doors figure heartbeat minigame","roblox doors figure heartbeat"),("Tower of Hell wrap jump","roblox tower of hell wrap jump"),("BedWars fireball bridge clutch","roblox bedwars fireball clutch"),("Blade Ball parry clutch","roblox blade ball parry clutch")],
 "Minecraft":[("warden sonic boom dodge","minecraft warden sonic boom dodge"),("water bucket ravine clutch","minecraft water bucket clutch ravine"),("mace wind charge slam","minecraft mace wind charge"),("elytra canyon bounce","minecraft elytra canyon")],
 "Fortnite":[("box fight peanut butter edit","fortnite peanut butter edit"),("zero build heal off","fortnite zero build heal off"),("shockwave endgame rotate","fortnite shockwave rotate"),("sniper headshot clip","fortnite sniper headshot")],
 "Facts":[("minecraft creeper pig bug","minecraft creeper pig bug"),("roblox oof sound removal","roblox oof sound removed"),("fortnite black hole event","fortnite black hole event"),("minecraft far lands","minecraft far lands")],
}
TOPICS=[TopicEntry(l,n,s,FORMATS[:]) for l,v in _SEEDS.items() for n,s in v]
def topics_by_lane(lane): return [t for t in TOPICS if t.lane==lane]
def is_forbidden(text): 
    b=text.lower(); return any(x in b for x in FORBIDDEN)
def validate_topics(min_per_lane=1):
    for lane in LANE_TARGETS:
        if len(topics_by_lane(lane))<min_per_lane: raise ValueError(lane)
    for t in TOPICS:
        if is_forbidden(t.name+" "+t.search_terms): raise ValueError(t.name)
