from __future__ import annotations

import requests
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class UnsplashImage:
    id: str
    url: str
    width: int
    height: int
    color: str
    photographer: str


class UnsplashClient:
    def __init__(self, access_key: str):
        self.access_key = access_key.strip()
        self.base_url = "https://api.unsplash.com"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Client-ID {self.access_key}",
            "Accept-Version": "v1",
        }

    def search_photos(
        self, 
        query: str, 
        per_page: int = 9, 
        page: int = 1
    ) -> List[UnsplashImage]:
        if not self.access_key:
            raise ValueError("Unsplash Access Key is empty")

        url = f"{self.base_url}/search/photos"
        params = {
            "query": query,
            "per_page": per_page,
            "page": page,
            "orientation": "landscape",
        }

        try:
            response = requests.get(
                url,
                headers=self._headers(),
                params=params,
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()

            images = []
            for photo in data.get("results", []):
                image = UnsplashImage(
                    id=photo.get("id"),
                    url=photo.get("urls", {}).get("regular"),
                    width=photo.get("width"),
                    height=photo.get("height"),
                    color=photo.get("color"),
                    photographer=photo.get("user", {}).get("name"),
                )
                images.append(image)
            return images
        except Exception as e:
            raise Exception(f"Failed to search Unsplash photos: {e}")
