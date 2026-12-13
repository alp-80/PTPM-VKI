from __future__ import annotations

import logging
import re
from typing import Any, Dict, Iterable, List, Optional

import requests
from bs4 import BeautifulSoup

from .database import DatabaseRepository, DuplicateIdError, RepositoryError

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class ParserError(Exception):
    pass


class ForumParser:
    DEFAULT_USER_AGENT = DEFAULT_USER_AGENT
    POST_SELECTORS = ("div.post", "article.post", "div.comment", "li.comment")
    ID_ATTRIBUTES = ("data-comment-id", "data-post-id", "data-message-id", "data-id")
    NAME_SELECTORS = (".author", ".username", ".user-name", ".nickname", "a.user", "[data-username]")
    MESSAGE_SELECTORS = (".message", ".post-content", ".post-message", ".content", ".text")
    ID_LINK_PATTERN = re.compile(r"#(?:post|comment|message)[-_]?(\d+)", re.IGNORECASE)
    TRAILING_NUMBER_PATTERN = re.compile(r"(\d+)\s*$")

    def __init__(self, *, timeout: float = 10.0, user_agent: Optional[str] = None,
                 session: Optional[requests.Session] = None) -> None:
        self.timeout = timeout
        self.headers = {
            "User-Agent": user_agent or self.DEFAULT_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        }
        self.session = session or requests.Session()
        self.session.headers.update(self.headers)

    def fetch(self, url: str, *, timeout: Optional[float] = None) -> str:
        try:
            response = self.session.get(
                url, headers=self.headers,
                timeout=self.timeout if timeout is None else timeout,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ParserError(f"Не удалось загрузить {url!r}: {exc}") from exc
        if not response.encoding or response.encoding.lower() == "iso-8859-1":
            response.encoding = response.apparent_encoding or "utf-8"
        return response.text

    def parse_page(self, url: str) -> List[Dict[str, Any]]:
        return self.parse_html(self.fetch(url))

    def parse_html(self, html: str) -> List[Dict[str, Any]]:
        if not html or not html.strip():
            raise ParserError("Получен пустой HTML-документ")
        soup = BeautifulSoup(html, "lxml")
        result, seen = [], set()
        for post in soup.select(", ".join(self.POST_SELECTORS)):
            data = self._parse_post(post)
            if data is None or data["id"] in seen:
                continue
            seen.add(data["id"])
            result.append(data)
        return result

    def _parse_post(self, post) -> Optional[Dict[str, Any]]:
        comment_id = self._extract_id(post)
        name = self._extract_name(post)
        message = self._extract_message(post)
        if comment_id is None or name is None or message is None:
            return None
        return {"id": comment_id, "name": name, "message": message}

    def _extract_id(self, post) -> Optional[int]:
        for attr in self.ID_ATTRIBUTES:
            value = post.get(attr)
            if isinstance(value, str) and value.strip().isdigit():
                return int(value.strip())
        match = self.TRAILING_NUMBER_PATTERN.search(post.get("id") or "")
        if match:
            return int(match.group(1))
        link = post.find("a", href=self.ID_LINK_PATTERN)
        if link is not None:
            match = self.ID_LINK_PATTERN.search(link.get("href", ""))
            if match:
                return int(match.group(1))
        return None

    def _extract_name(self, post) -> Optional[str]:
        for selector in self.NAME_SELECTORS:
            node = post.select_one(selector)
            if node is None:
                continue
            value = node.get("data-username") or node.get_text(" ", strip=True)
            if value and value.strip():
                return value.strip()
        return None

    def _extract_message(self, post) -> Optional[str]:
        for selector in self.MESSAGE_SELECTORS:
            node = post.select_one(selector)
            if node is None:
                continue
            inner_html = node.decode_contents().strip()
            if inner_html:
                return inner_html
            text = node.get_text(" ", strip=True)
            if text:
                return text
        return None

    def save_to_db(self, parsed_data: Iterable[Dict[str, Any]],
                   repository: DatabaseRepository) -> int:
        saved = 0
        for item in parsed_data:
            if not isinstance(item, dict):
                continue
            try:
                repository.add(int(item["id"]), str(item["name"]), str(item["message"]))
            except DuplicateIdError:
                logger.warning("id=%s уже есть — пропущено", item.get("id"))
            except (KeyError, TypeError, ValueError, RepositoryError) as exc:
                logger.warning("id=%s не сохранено: %s", item.get("id", "?"), exc)
            else:
                saved += 1
        return saved