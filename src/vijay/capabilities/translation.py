"""Translation capability — text translation using free API."""

import json
import urllib.parse
import urllib.request

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


LANG_MAP = {
    "spanish": "es", "french": "fr", "german": "de", "italian": "it",
    "portuguese": "pt", "russian": "ru", "japanese": "ja", "korean": "ko",
    "chinese": "zh", "arabic": "ar", "hindi": "hi", "dutch": "nl",
    "polish": "pl", "turkish": "tr", "vietnamese": "vi", "thai": "th",
    "swedish": "sv", "danish": "da", "finnish": "fi", "norwegian": "no",
    "czech": "cs", "romanian": "ro", "hungarian": "hu", "ukrainian": "uk",
    "greek": "el", "hebrew": "he", "indonesian": "id", "malay": "ms",
}


@ToolRegistry.register("translation")
class TranslationTool(BaseTool):
    tool_id = "translation"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="translation",
            description="Translate text between languages",
            priority=40,
            timeout_seconds=15,
            metadata={"keywords": ["translate", "translation", "in spanish", "in french", "say in"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").strip()
        t = text.lower()

        target_lang = "en"
        source_lang = "auto"
        content = text

        for lang_name, code in LANG_MAP.items():
            if f" to {lang_name}" in t or f" in {lang_name}" in t or f" into {lang_name}" in t:
                target_lang = code
                for sep in [f" to {lang_name}", f" in {lang_name}", f" into {lang_name}"]:
                    parts = text.lower().split(sep, 1)
                    if len(parts) > 1 and parts[0].strip():
                        content = parts[0].strip()
                    elif len(parts) > 1:
                        content = parts[1].strip() if parts[1].strip() else content
                    break
                break

        if content == text and target_lang != "en":
            for lang_name, code in LANG_MAP.items():
                if code == target_lang:
                    content = text.replace(f"translate to {lang_name}", "", 1).replace(f"translate into {lang_name}", "", 1).strip()
                    break

        if content.startswith("translate ") and len(content) > 10:
            content = content[10:].strip()
        if content.startswith("say ") and len(content) > 4:
            content = content[4:].strip()

        if not content or len(content) < 2:
            return ToolResult(success=False, output='Say "translate hello to spanish" or "say good morning in french"')

        lines = [_translate(content, source_lang, target_lang) for _ in range(3)]
        result = lines[0] if lines else None
        if result:
            return ToolResult(success=True, output=result)
        return ToolResult(success=False, output="Translation failed")


def _translate(text: str, source: str, target: str) -> str:
    try:
        url = f"https://lingva.ml/api/v1/{source}/{target}/{urllib.parse.quote(text)}"
        req = urllib.request.Request(url, headers={"User-Agent": "VIJAY/1.0"})
        r = urllib.request.urlopen(req, timeout=10)
        data = json.loads(r.read())
        return data.get("translation", text)
    except Exception:
        pass
    try:
        url = "https://libretranslate.de/translate"
        data = json.dumps({"q": text, "source": source, "target": target}).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        r = urllib.request.urlopen(req, timeout=10)
        result = json.loads(r.read())
        return result.get("translatedText", text)
    except Exception:
        pass
    try:
        import urllib.parse
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={source}&tl={target}&dt=t&q={urllib.parse.quote(text)}"
        req = urllib.request.Request(url, headers={"User-Agent": "VIJAY/1.0"})
        r = urllib.request.urlopen(req, timeout=10)
        data = json.loads(r.read())
        return "".join(sentence[0] for sentence in data[0] if sentence[0])
    except Exception:
        return f"[Translation to {target} failed]"
