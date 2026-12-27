"""Vision step done by Gemini instead of the keyword list.

Same analyse() method as KeywordVision, so the pipeline does not change.

The API key is read from the GEMINI_API_KEY environment variable, which comes
from the .env file. The key is never written in code and .env is never committed.

python -m drone_agent run --vision gemini
python -m drone_agent models          # list the model names your key can use
"""
import os
import time

from .models import FrameAnalysis, TextFrame

# Choose the model with GEMINI_MODEL in .env. Run `python -m drone_agent models`
# to see what your key can actually use before trusting this default.
DEFAULT_MODEL = "gemini-3.8-flash"

TRIES = 4          # first attempt plus three retries
FIRST_WAIT = 2.0   # seconds; doubles each retry
RETRY_CODES = {429, 500, 502, 503, 504}
REQUEST_TIMEOUT_MS = 60_000   # a stuck connection must not hang the whole patrol

KINDS = ["person", "animal", "vehicle", "fire", "unknown", "other"]
ACTIVITIES = ["walking", "standing", "running", "crouching", "climbing",
              "carrying", "parked", "unloading", "looking", "moving", "hiding"]

# Written out flat on purpose: a schema with $ref is not accepted everywhere,
# and this way the exact shape we ask for is readable in one place.
SCHEMA = {
    "type": "object",
    "properties": {
        "objects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": KINDS},
                    "label": {"type": "string"},
                    "colour": {"type": ["string", "null"]},
                    "activity": {"type": ["string", "null"], "enum": ACTIVITIES + [None]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["kind", "label", "confidence"],
            },
        }
    },
    "required": ["objects"],
}

PROMPT = f"""You are reading one frame from a security drone patrolling a warehouse.

Frame {{frame_id}}, taken at {{time}}:
"{{text}}"

List every object you can see in that frame. Rules:
- One entry per object. Three people means three entries, not one entry saying three.
- label is the plain singular word for the thing, such as person, guard, truck, dog.
- kind is one of: {", ".join(KINDS)}.
- activity is one of: {", ".join(ACTIVITIES)}, or null if the frame does not say.
- colour only if the frame says it, otherwise null.
- confidence is 0 to 1. Use 0.4 or lower when the frame says the shape is unclear,
  a shadow, blurry, or uses a word like maybe or possibly. Use 0.9 when it is plain.
- If the frame says nothing is visible, return an empty list.
Do not guess anything the frame does not say."""


def api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Put it in a .env file next to README.md as\n"
            "    GEMINI_API_KEY=your-key-here\n"
            ".env is in .gitignore, so it is never committed."
        )
    return key


def build_client():
    from google import genai  # imported here so the rest of the app needs no SDK
    from google.genai.types import HttpOptions
    return genai.Client(
        api_key=api_key(),
        http_options=HttpOptions(timeout=REQUEST_TIMEOUT_MS),
    )


def retry_after(error) -> bool:
    """True when the error is worth trying again: rate limit or a server problem."""
    return getattr(error, "code", None) in RETRY_CODES


def with_retries(call, sleep=time.sleep):
    """Run call(). Retry a rate limit or a server problem, with the wait doubling."""
    wait = FIRST_WAIT
    for attempt in range(1, TRIES + 1):
        try:
            return call()
        except Exception as error:
            if attempt == TRIES or not retry_after(error):
                raise
            sleep(wait)
            wait *= 2


def ask_text(client, model: str, prompt: str, sleep=time.sleep) -> str:
    """One plain-text question to the model."""
    return with_retries(
        lambda: client.interactions.create(model=model, input=prompt).output_text, sleep)


class GeminiVision:
    def __init__(self, client=None, model: str | None = None, sleep=time.sleep):
        self.client = client or build_client()
        self.model = model or os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
        self.sleep = sleep

    def ask(self, frame: TextFrame) -> str:
        interaction = self.client.interactions.create(
            model=self.model,
            input=PROMPT.format(frame_id=frame.frame_id, time=frame.time, text=frame.text),
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": SCHEMA,
            },
        )
        return interaction.output_text

    def analyse(self, frame: TextFrame) -> FrameAnalysis:
        """One frame in, a validated FrameAnalysis out.

        Raises on failure. process() catches it and stores the frame with the
        reason, so one bad frame never stops the patrol.
        """
        answer = with_retries(lambda: self.ask(frame), self.sleep)
        # Gemini can return text that is not the shape we asked for. Pydantic is
        # what decides, not the model.
        return FrameAnalysis.model_validate_json(answer)
