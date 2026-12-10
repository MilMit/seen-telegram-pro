"""Smart input parser for Telegram channels, post URLs, and post ranges."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


_URL_RE = re.compile(
    r"^(?:https?://)?(?:t\.me|telegram\.me|telegram\.dog)/(?:s/)?([A-Za-z0-9_]{3,64})(?:/(\d+(?:-\d+)?(?:,\d+)*))?/?(?:\?.*)?$"
)
_CHANNEL_ONLY_RE = re.compile(r"^@?([A-Za-z0-9_]{3,64})$")


@dataclass(frozen=True)
class ParsedTarget:
    """Normalized Telegram target parsed from user input."""

    channel: str
    posts: List[int]

    @property
    def is_channel_only(self) -> bool:
        return len(self.posts) == 0


def _expand_post_spec(spec: str) -> List[int]:
    """Expand a post specification like '12', '10-15', or '10,12,15-17' into sorted unique ints."""
    posts: List[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                raise ValueError(f"Invalid post range: {part}")
            start, end = int(bounds[0]), int(bounds[1])
            if start <= 0 or end <= 0:
                raise ValueError("Post IDs must be positive integers")
            if end < start:
                raise ValueError(f"Range end ({end}) cannot be less than start ({start})")
            if end - start > 500:
                raise ValueError("Post range cannot exceed 500 posts at once")
            posts.extend(range(start, end + 1))
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid post ID: {part}")
            val = int(part)
            if val <= 0:
                raise ValueError("Post IDs must be positive integers")
            posts.append(val)

    # Preserve order while deduplicating
    seen = set()
    unique_posts: List[int] = []
    for p in posts:
        if p not in seen:
            seen.add(p)
            unique_posts.append(p)
    return unique_posts


def parse_target(target: str, post_spec: str | None = None) -> ParsedTarget:
    """Parse a Telegram URL, channel/post string, or @channel with optional post_spec.

    Examples:
        parse_target("https://t.me/my_channel/1551")
        parse_target("t.me/my_channel/100-105")
        parse_target("@my_channel", "100,102,105-107")
        parse_target("my_channel/42")
    """
    raw = target.strip()
    if not raw:
        raise ValueError("Target channel or URL cannot be empty")

    url_match = _URL_RE.match(raw)
    if url_match:
        channel = url_match.group(1)
        inline_spec = url_match.group(2)
        combined_spec = post_spec.strip() if post_spec and post_spec.strip() else inline_spec
        posts = _expand_post_spec(combined_spec) if combined_spec else []
        return ParsedTarget(channel=channel, posts=posts)

    chan_match = _CHANNEL_ONLY_RE.match(raw)
    if chan_match:
        channel = chan_match.group(1)
        posts = _expand_post_spec(post_spec.strip()) if post_spec and post_spec.strip() else []
        return ParsedTarget(channel=channel, posts=posts)

    raise ValueError(f"Could not parse Telegram target: {target}")
