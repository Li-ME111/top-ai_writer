from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import jieba
import matplotlib.pyplot as plt
from wordcloud import WordCloud


@dataclass
class WordCloudResult:
    words: List[str]
    fig: "plt.Figure"


def make_wordcloud_from_topic(
    *,
    topic: str,
    keywords_csv: str,
    width: int = 900,
    height: int = 500,
    font_path: Optional[str] = None,
) -> WordCloudResult:
    words = _parse_keywords_csv(keywords_csv)
    if not words:
        words = [w for w in jieba.cut(topic) if w.strip()]
    freqs = _to_freqs(words)

    wc = WordCloud(
        width=width,
        height=height,
        background_color="white",
        font_path=font_path,
        collocations=False,
        max_words=200,
        max_font_size=150,
        min_font_size=10,
        prefer_horizontal=0.8,
    ).generate_from_frequencies(freqs)

    fig = plt.figure(figsize=(width / 100, height / 100))
    plt.imshow(wc, interpolation="bilinear")
    plt.axis("off")
    plt.tight_layout(pad=0)
    return WordCloudResult(words=words, fig=fig)


def _parse_keywords_csv(text: str) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    parts = [p.strip() for p in text.replace("，", ",").split(",")]
    return [p for p in parts if p]


def _to_freqs(words: List[str]) -> Dict[str, int]:
    freqs: Dict[str, int] = {}
    for i, w in enumerate(words):
        # 简单降权：越靠前权重越高
        weight = max(1, len(words) - i)
        freqs[w] = freqs.get(w, 0) + weight
    return freqs

