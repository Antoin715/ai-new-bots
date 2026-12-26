import io
import os
import requests
from google import genai
from google.genai import types
from PIL import Image

BOT_TOKEN = os.environ["9027629702:AAF_-AEA_rwRGuMcHcI0XOM7rI0GHVyggwI"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

TEXT_MODEL = "gemini-2.5-flash"
IMAGE_MODEL = "imagen-3.0-generate-002"

CAPTION_LIMIT = 1024
MESSAGE_LIMIT = 4096
COVER_PATH = "cover.jpg"


def generate_news_and_prompt(client: genai.Client) -> tuple[str, str]:
    prompt = (
        "Give me today's top 3 AI news highlights in concise bullet points. "
        "Then write one short line starting with 'IMAGE_PROMPT:' describing a clean "
        "editorial cover illustration for today's AI news (no text overlays)."
    )
    resp = client.models.generate_content(model=TEXT_MODEL, contents=prompt)
    raw_text = (resp.text or "Today's AI news update.").strip()

    news_lines: list[str] = []
    image_prompt = "Clean modern editorial illustration of artificial intelligence news, dark blue and cyan lighting, no text."

    for line in raw_text.splitlines():
        if line.strip().upper().startswith("IMAGE_PROMPT:"):
            image_prompt = line.split(":", 1)[1].strip() or image_prompt
        else:
            news_lines.append(line)

    news_text = "\n".join(news_lines).strip() or "Today's AI news update."
    return news_text, image_prompt


def generate_cover_image(client: genai.Client, image_prompt: str, output_path: str) -> str:
    result = client.models.generate_images(
        model=IMAGE_MODEL,
        prompt=image_prompt,
        config=types.GenerateImagesConfig(
            number_of_images=1,
            output_mime_type="image/jpeg",
            aspect_ratio="16:9",
        ),
    )
    image_bytes = result.generated_images[0].image.image_bytes
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image.save(output_path, format="JPEG", quality=90)
    return output_path


def send_telegram_message(text: str) -> None:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for start in range(0, len(text), MESSAGE_LIMIT):
        chunk = text[start : start + MESSAGE_LIMIT]
        resp = requests.post(url, data={"chat_id": CHAT_ID, "text": chunk}, timeout=30)
        resp.raise_for_status()


def send_news_to_telegram(news_text: str, image_path: str) -> None:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"

    if len(news_text) <= CAPTION_LIMIT:
        with open(image_path, "rb") as img:
            resp = requests.post(
                url,
                data={"chat_id": CHAT_ID, "caption": news_text},
                files={"photo": img},
                timeout=60,
            )
        resp.raise_for_status()
        return

    # Caption exceeds 1024 chars: send photo with short caption, then full text via sendMessage.
    short_caption = "Today's AI News Digest (full text below)"
    with open(image_path, "rb") as img:
        resp = requests.post(
            url,
            data={"chat_id": CHAT_ID, "caption": short_caption[:CAPTION_LIMIT]},
            files={"photo": img},
            timeout=60,
        )
    resp.raise_for_status()
    send_telegram_message(news_text)


def main() -> None:
    client = genai.Client(api_key=GEMINI_API_KEY)
    news_text, image_prompt = generate_news_and_prompt(client)
    image_path = generate_cover_image(client, image_prompt, COVER_PATH)
    send_news_to_telegram(news_text, image_path)
    print("AI news and cover image sent to Telegram.")


if __name__ == "__main__":
    main()
