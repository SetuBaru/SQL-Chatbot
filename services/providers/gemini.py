import json
import os
import urllib.request
import urllib.error
from typing import Dict, List, Tuple


class GeminiProvider:
    def __init__(self, model: str) -> None:
        self.model = model
        self.api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise RuntimeError("Missing GOOGLE_API_KEY/GEMINI_API_KEY for Gemini provider")

    def complete(self, messages: List[Dict[str, str]]) -> Tuple[str, Dict[str, int]]:
        # Convert chat messages to a single prompt with roles.
        # Gemini expects content parts; we'll merge into a single user turn with system preface.
        prompt = _messages_to_prompt(messages)
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 512,
            },
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            try:
                err_body = e.read().decode("utf-8")
            except Exception:
                err_body = ""
            raise RuntimeError(f"Gemini API HTTP {e.code}: {e.reason} {err_body}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"Gemini API connection error: {e}") from e

        try:
            obj = json.loads(body)
        except Exception as e:
            raise RuntimeError(f"Gemini API returned non-JSON: {body[:256]}") from e
        text = _extract_text(obj)
        usage = _estimate_tokens(prompt, text)
        return text, usage


def _messages_to_prompt(messages: List[Dict[str, str]]) -> str:
    lines: List[str] = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "system":
            lines.append("[system]\n" + content)
        elif role == "assistant":
            lines.append("[assistant]\n" + content)
        else:
            lines.append("[user]\n" + content)
        lines.append("")
    return "\n".join(lines).strip()


def _extract_text(obj: Dict) -> str:
    # Gemini REST returns candidates -> content -> parts -> text
    try:
        candidates = obj.get("candidates") or []
        if not candidates:
            return json.dumps({"answer": "Model returned no candidates.", "sql": "-- no sql"})
        parts = candidates[0].get("content", {}).get("parts", [])
        if not parts:
            return json.dumps({"answer": "Model returned empty content.", "sql": "-- no sql"})
        texts = []
        for p in parts:
            t = p.get("text")
            if t:
                texts.append(t)
        return "\n".join(texts).strip() or json.dumps({"answer": "Empty response.", "sql": "-- no sql"})
    except Exception as e:
        return json.dumps({"answer": f"Parsing error: {e}", "sql": "-- no sql"})


def _estimate_tokens(prompt: str, completion: str) -> Dict[str, int]:
    # Crude estimation; no external tokenizer allowed.
    pt = max(1, len(prompt.split()))
    ct = max(1, len(completion.split()))
    return {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct}


