"""Rules that must not drift back: a character sheet neutralises the clothes only (makeup, piercings, braids stay),
sung shots stay close and calm, the H3 scene text range is 280-500 words. stdlib only, 0 credits."""
import importlib.util
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(REPO, ".claude", "skills")


def read(*parts):
    with open(os.path.join(SKILLS, *parts), encoding="utf-8") as f:
        return f.read()


def load_sheet_builder():
    path = os.path.join(SKILLS, "mv-character-sheet", "scripts", "build_sheet_prompt.py")
    spec = importlib.util.spec_from_file_location("build_sheet_prompt", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CharacterSheet(unittest.TestCase):
    def test_only_the_clothes_are_neutral(self):
        b = load_sheet_builder()
        for layout in (b.LAYOUT_PERSON, b.LAYOUT_GROUP):
            self.assertNotIn("jewellery", layout)
            self.assertIn("with no print.", layout)
        for kind in ("character", "group"):
            self.assertIn("not in the description", b.AVOID[kind])
        rules = read("mv-character-sheet", "references", "description-rules.md")
        self.assertIn("makeup and piercings", rules)
        self.assertIn("braided", rules)


class SafeDirection(unittest.TestCase):
    def test_sung_shots_are_waist_up_and_calm(self):
        text = read("mv-video-prompt", "references", "lipsync.md")
        for phrase in ("medium (waist up) as the default", "Knees-up medium-wide is as far as it goes", "at most about 30°",
                       "just the singer(s) of that line", "one or two shots"):
            self.assertIn(phrase, text)

    def test_storyboard_no_longer_asks_for_a_wide_sung_frame(self):
        self.assertNotIn("with a frame wide enough to see the action", read("mv-storyboard", "SKILL.md"))

    def test_no_speed_sentence(self):
        self.assertNotIn("one speed sentence in the tail is enough", read("mv-video-prompt", "references",
                                                                          "writing-shots.md"))


class H3Length(unittest.TestCase):
    def test_word_range(self):
        self.assertIn("280–500 words", read("mv-video-prompt", "references", "minimax-h3.md"))
        self.assertNotIn("250–550", read("mv-video-prompt", "SKILL.md"))


if __name__ == "__main__":
    unittest.main()
