from __future__ import annotations

import random
from typing import List

from .title_templates import templates


def generate_local_titles(topic: str, style: str, count: int) -> List[str]:
    if style == "随机":
        style = random.choice(list(templates.keys()))
    selected_templates = templates[style]
    chosen = random.sample(selected_templates, min(count, len(selected_templates)))
    return [f"{i}. {t.replace('{topic}', topic)}" for i, t in enumerate(chosen, 1)]

