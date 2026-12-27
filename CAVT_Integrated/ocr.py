"""Read the photos in scans/ with OpenAI and add them to the search. Run from ~/cavt."""
import base64
import json
from pathlib import Path



from answer import MODEL

PROMPT = """Copy the text in this image exactly, in its original language.
Don't translate, correct or add anything. Write [unclear] for any word or
number you can't read with confidence. Return only the text."""

def extract_image(image, client):
    kind = "png" if image.suffix.lower() == ".png" else "jpeg"
    data = base64.b64encode(image.read_bytes()).decode()
    response = client.responses.create(
        model=MODEL, store=False,
        input=[{"role": "user", "content": [
            {"type": "input_text", "text": PROMPT},
            {"type": "input_image", "image_url": f"data:image/{kind};base64,{data}"},
        ]}],
    )
    text = response.output_text.strip()
    return text
