"""
config.py
---------
Central configuration for the Post Archiver tool.

Edit the values below to change behavior without touching the
rest of the codebase.
"""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
    # The page you want to archive. Change this whenever you need to
    # point the tool at a different URL.
    TARGET_URL: str = "https://example.com/placeholder-url"

    # Where the Word document will be written.
    OUTPUT_PATH: Path = Path("posts.txt")

    # Browser behavior
    HEADLESS: bool = False  # Must stay False so you can log in manually.
    USER_DATA_DIR: Path = Path("./browser_profile")  # Persists your login/session.
    NAVIGATION_TIMEOUT_MS: int = 30_000

    # Scrolling / infinite-load behavior
    SCROLL_PAUSE_MS: int = 1500          # Wait time after each scroll, in ms.
    MAX_SCROLL_ATTEMPTS_NO_GROWTH: int = 3  # Stop after N consecutive scrolls
                                             # that yield no new posts.
    SCROLL_STEP_PX: int = 1800

    # Retry behavior for transient failures (network blips, slow renders, etc.)
    MAX_RETRIES: int = 3
    RETRY_BACKOFF_SECONDS: float = 2.0

    # Candidate CSS/role-based selectors to consider as "post containers".
    # These are intentionally generic and ordered from most to least
    # semantic/stable. The extractor tries each strategy in turn rather
    # than relying on a single brittle class name.
    POST_CONTAINER_SELECTORS = [
        ".feed-shared-update-v2",
        ".update-components-update-v2",

        "article",
        "[role='article']",
        "[data-testid*='post' i]",
        "[role='listitem']",
    ]

    # Selectors for the "X reposted this" banner LinkedIn renders above
    # shared/reposted content. A container matching these holds someone
    # else's original post being shared, not one authored by this page.
    REPOST_INDICATOR_SELECTORS = [
        ".update-components-header__text-view",
        ".update-components-header",
    ]

    # Candidate selectors for the timestamp inside a post container.
    # Ordered from most specific/reliable to most generic. The generic
    # fallbacks (aria-hidden spans, post links) can also match unrelated
    # text like the author's name, so _extract_date() additionally
    # validates candidates against a "looks like a date" pattern.
    TIME_SELECTORS = [
        "time",
        ".update-components-actor__sub-description",
        ".update-components-actor__subtitle",
        "span[aria-hidden='true']",
        "a[href*='/posts/']",
    ]

    # Words/phrases that, if a block of text consists ONLY of them, mark it
    # as UI chrome (buttons, reactions, etc.) rather than real post content.
    NOISE_TEXT_TOKENS: list = field(default_factory=lambda: [
        "like", "comment", "share", "reply", "replies", "retweet", "repost",
        "follow", "following", "sponsored", "promoted", "ad", "advertisement",
        "see translation", "more", "...more", "save", "send", "view profile",
        "report", "hide", "mute",
    ])
