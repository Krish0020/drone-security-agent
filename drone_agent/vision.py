"""Vision step: turn one frame into a validated FrameAnalysis.

Stage 1 uses KeywordVision. It is NOT AI: it only looks for known words in a
text frame. It lets us build and test everything else without an API key.
Gemini will replace it later with the same analyse() method.
"""
import re

from .models import DetectedObject, FrameAnalysis, TextFrame

KINDS = {
    "person": "person", "people": "person", "man": "person", "woman": "person",
    "guard": "person", "guards": "person", "driver": "person",
    "dog": "animal", "cat": "animal", "animal": "animal", "bird": "animal",
    "truck": "vehicle", "car": "vehicle", "van": "vehicle", "forklift": "vehicle",
    "fire": "fire", "smoke": "fire", "flames": "fire",
    "shape": "unknown", "figure": "unknown",
}
# Store one spelling, so "guards" and "guard" count as the same thing.
SINGULAR = {"people": "person", "guards": "guard", "flames": "fire"}
NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5}
COLOURS = {"black", "white", "red", "blue", "green", "yellow", "brown", "grey", "orange"}
ACTIVITIES = {"walking", "standing", "running", "crouching", "climbing", "carrying",
              "parked", "unloading", "looking", "moving", "hiding"}
UNSURE_WORDS = {"maybe", "possibly", "unclear", "shadow", "blurry"}

SURE, UNSURE = 0.9, 0.4


class KeywordVision:
    def analyse(self, frame: TextFrame) -> FrameAnalysis:
        objects = []
        for sentence in re.split(r"[.;]", frame.text.lower()):
            words = re.findall(r"[a-z]+", sentence)
            if not words or words[0] == "no":  # "No people visible"
                continue
            confidence = UNSURE if UNSURE_WORDS & set(words) else SURE
            for i, word in enumerate(words):
                if word not in KINDS:
                    continue
                before = words[max(0, i - 3):i]
                after = words[i + 1:]
                count = next((NUMBERS[w] for w in before if w in NUMBERS), 1)
                item = DetectedObject(
                    kind=KINDS[word],
                    label=SINGULAR.get(word, word),
                    colour=next((w for w in before if w in COLOURS), None),
                    activity=next((w for w in after if w in ACTIVITIES), None),
                    confidence=confidence,
                )
                objects += [item] * count
        return FrameAnalysis(objects=objects)
