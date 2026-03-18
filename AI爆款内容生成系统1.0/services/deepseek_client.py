from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, Generator, Iterable, Optional, Tuple

import requests


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    @classmethod
    def from_dict(cls, d: Dict) -> "Usage":
        return cls(
            prompt_tokens=int(d.get("prompt_tokens", 0) or 0),
            completion_tokens=int(d.get("completion_tokens", 0) or 0),
            total_tokens=int(d.get("total_tokens", 0) or 0),
        )


class DeepSeekClient:
    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com"):
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }

    def chat_completions_stream(
        self,
        *,
        model: str,
        user_content: str,
        system_content: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> Generator[Tuple[str, Optional[Usage]], None, None]:
        """
        Yields (delta_text, usage_if_available).
        Usage is typically only available on the last chunk (provider-dependent).
        """
        if not self.api_key:
            raise ValueError("API key is empty")

        url = f"{self.base_url}/chat/completions"
        messages = []
        if system_content:
            messages.append({"role": "system", "content": system_content})
        messages.append({"role": "user", "content": user_content})

        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        usage: Optional[Usage] = None

        with requests.post(
            url,
            headers=self._headers(),
            json=payload,
            stream=True,
            timeout=180,
        ) as resp:
            resp.raise_for_status()
            for raw in _iter_sse_data_lines(resp.iter_lines(decode_unicode=True)):
                if raw == "[DONE]":
                    break

                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                if isinstance(obj, dict) and "usage" in obj and obj["usage"]:
                    try:
                        usage = Usage.from_dict(obj["usage"])
                    except Exception:
                        usage = usage

                delta = _extract_delta_text(obj)
                if delta:
                    yield delta, None

        yield "", usage


def _iter_sse_data_lines(lines: Iterable[str]) -> Generator[str, None, None]:
    for line in lines:
        if not line:
            continue
        line = line.strip()
        if not line.startswith("data:"):
            continue
        data = line[len("data:") :].strip()
        if data:
            yield data


def _extract_delta_text(obj: Dict) -> str:
    # OpenAI-compatible stream: choices[0].delta.content
    try:
        choices = obj.get("choices") or []
        if not choices:
            return ""
        delta = choices[0].get("delta") or {}
        content = delta.get("content")
        return content or ""
    except Exception:
        return ""

