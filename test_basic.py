import tempfile,unittest
from pathlib import Path
from src.notifier import build_failure_message,build_success_message
from src.planner import choose_format,choose_lane,choose_topic,load_lane_targets
from src.topics import FORMATS,LANE_TARGETS,TOPICS,topics_by_lane,validate_topics
class T(unittest.TestCase):
    def test_topics(self):
        validate_topics()
        for t in TOPICS: self.assertNotIn("gta",(t.name+t.search_terms).lower())
    def test_lane_balance(self):
        counts={k:0 for k in LANE_TARGETS}
        for _ in range(100): counts[choose_lane(dict(LANE_TARGETS),counts)]+=1
        self.assertAlmostEqual(counts["Roblox"],45,delta=2); self.assertAlmostEqual(counts["Facts"],10,delta=2)
    def test_format_no_repeat(self): self.assertNotEqual(choose_format(None,"Story",[]),"Story")
    def test_notifier(self):
        m=build_success_message({"lane":"Roblox","format":"Story","topic":"x","title":"y","voice_engine":"kokoro:am_michael","size_bytes":1048576,"duration":26})
        self.assertIn("\n",m); self.assertNotIn("\\n",m)
        self.assertIn("\n",build_failure_message("sourcer","no clip"))
    def test_channels(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"channels.txt"; p.write_text("Roblox 45\nMinecraft 30\nFortnite 15\nFacts 10\n")
            self.assertEqual(load_lane_targets(p),LANE_TARGETS)
if __name__=="__main__": unittest.main()
