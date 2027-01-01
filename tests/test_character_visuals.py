import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from scripts.check_character_visuals import load_manifest, validate_pose

class CharacterVisualPolicyTests(unittest.TestCase):
    def manifest(self):
        return {
            "schema_version":1,"project":"Wealth Factory","production_main_character":"Student Hustler",
            "characters":{
                "Student Hustler":{"production_enabled":True},
                "Naya":{"production_enabled":False,"visual_status":"awaiting_original_reference_asset"},
                "Max":{"production_enabled":False,"visual_status":"awaiting_original_reference_asset"},
                "Monsieur Frais":{"production_enabled":False,"visual_status":"awaiting_original_reference_asset"},
                "Elias":{"production_enabled":False,"visual_status":"awaiting_original_reference_asset"}
            }
        }
    def test_secondary_characters_must_stay_disabled(self):
        data=self.manifest()
        data["characters"]["Naya"]["production_enabled"]=True
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"manifest.json"; path.write_text(json.dumps(data),encoding="utf-8")
            with self.assertRaises(ValueError): load_manifest(path)
    def test_pose_requires_transparency_and_resolution(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"pose.webp"
            Image.new("RGBA",(1024,1024),(0,0,0,0)).save(path,"WEBP",lossless=True)
            with self.assertRaises(ValueError): validate_pose(path,900,900)
    def test_official_portrait_dimensions_are_consistent_with_renderer(self):
        manifest = json.loads((Path(__file__).resolve().parents[1] / "config/character-visuals.json").read_text(encoding="utf-8"))
        spec = manifest["animation_qa"]
        self.assertEqual((spec["min_width"], spec["min_height"]), (250, 900))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "portrait.webp"
            im = Image.new("RGBA", (351, 941), (0, 0, 0, 0))
            from PIL import ImageDraw
            ImageDraw.Draw(im).ellipse((20, 20, 330, 920), fill=(255, 255, 255, 255))
            im.save(path, "WEBP", lossless=True)
            result = validate_pose(path, spec["min_width"], spec["min_height"])
            self.assertEqual(result["size"], [351, 941])

    def test_valid_pose_passes(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"pose.webp"
            im=Image.new("RGBA",(1024,1024),(0,0,0,0))
            from PIL import ImageDraw
            ImageDraw.Draw(im).ellipse((200,100,800,950),fill=(255,255,255,255))
            im.save(path,"WEBP",lossless=True)
            result=validate_pose(path,900,900)
            self.assertEqual(result["size"],[1024,1024])

if __name__=="__main__": unittest.main()
