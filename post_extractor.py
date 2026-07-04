"""
post_extractor.py
------------------
Extracts post date + text from the currently loaded DOM, using several
fallback locator strategies so the tool is resilient to markup changes
across (and within) sites.

Design notes:
- We never hardcode a single brittle CSS class. Instead we try a
  prioritized list of generic/semantic selectors (see config.py) and
  use whichever one actually matches content on the page.
- "Noise" filtering removes short UI-chrome strings (Like, Share,
  Comment, etc.) rather than relying on excluding specific button
  classes, since those vary site to site.
"""

import hashlib
import logging
import re
from dataclasses import dataclass
from typing import List, Optional

from playwright.sync_api import Page, Locator

from config import Config
from retry import retry

logger = logging.getLogger(__name__)

# Matches LinkedIn-style relative timestamps ("2d", "3w", "1mo", "5h",
# "Just now") or absolute dates ("11th August 2025", "August 11, 2025",
# "2025-08-11"). Used to reject false-positive matches (e.g. author
# names) picked up by the more generic timestamp selectors.
_DATE_PATTERN = re.compile(
    r"^\s*("
    r"\d+\s*(s|sec|secs|second|seconds|m|min|mins|minute|minutes|h|hr|hrs|hour|hours"
    r"|d|day|days|w|wk|wks|week|weeks|mo|mos|month|months|y|yr|yrs|year|years)\b"
    r"|just now"
    r"|yesterday"
    r"|today"
    r"|\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}(st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
    r"|(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}"
    r")",
    re.IGNORECASE,
)

# Matches LinkedIn's "X reposted this" banner text.
_REPOST_PATTERN = re.compile(r"\breposted\b", re.IGNORECASE)


@dataclass
class Post:
    date: str
    text: str

    def fingerprint(self) -> str:
        """Stable hash used for de-duplication, independent of date
        formatting quirks (e.g. relative vs absolute timestamps).
        """
        normalized = " ".join(self.text.split()).lower()
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class PostExtractor:
    def __init__(self, page: Page, cfg: Config):
        self.page = page
        self.cfg = cfg
        self._seen_fingerprints: set[str] = set()

    # ------------------------------------------------------------------
    # Locator discovery
    # ------------------------------------------------------------------
    def _find_post_containers(self) -> Locator:

        best_locator = None
        best_count = 0

        logger.info("Searching for post containers...")

        for selector in self.cfg.POST_CONTAINER_SELECTORS:

            try:
                locator = self.page.locator(selector)
                count = locator.count()

                logger.info("%s -> %d matches", selector, count)

                if count > best_count:
                    best_count = count
                    best_locator = locator

            except Exception as e:
                logger.debug("%s failed: %s", selector, e)

        if best_locator:
            logger.info(
                "Using selector with %d matches.",
                best_count,
            )
            return best_locator

        logger.warning("No matching post containers found.")
        return self.page.locator("__no_match__")
    def current_post_count(self) -> int:
        """Used by the scroll loader to detect when new content stops
        appearing. Cheap count-only call, no extraction.
        """
        try:
            return self._find_post_containers().count()
        except Exception:  # noqa: BLE001
            return 0

    # ------------------------------------------------------------------
    # Field extraction
    # ------------------------------------------------------------------
    @staticmethod
    def _clean_date_text(text: str) -> str:
        """Strips trailing chrome from timestamp text, e.g.
        "2d • Edited • 🌐" -> "2d".
        """
        first_segment = text.split("•")[0].strip()
        return first_segment or text.strip()

    def _extract_date(self, container: Locator) -> str:
        """Tries multiple strategies to find a human-visible date.

        Generic selectors (aria-hidden spans, post links) can also match
        unrelated text such as the author's name, so every candidate is
        checked against _DATE_PATTERN before being accepted. If nothing
        validates, we fall back to the first non-empty candidate found
        rather than silently returning "Unknown date".
        """
        fallback: Optional[str] = None

        for selector in self.cfg.TIME_SELECTORS:
            try:
                candidates = container.locator(selector)
                count = min(candidates.count(), 5)

                for i in range(count):
                    candidate = candidates.nth(i)

                    # Prefer a machine-readable datetime attribute if present.
                    datetime_attr = candidate.get_attribute("datetime")
                    if datetime_attr:
                        return datetime_attr.strip()

                    title_attr = candidate.get_attribute("title")
                    if title_attr and _DATE_PATTERN.match(title_attr.strip()):
                        return title_attr.strip()

                    visible_text = candidate.inner_text().strip()
                    if not visible_text:
                        continue

                    cleaned = self._clean_date_text(visible_text)
                    if _DATE_PATTERN.match(cleaned):
                        return cleaned

                    if fallback is None:
                        fallback = title_attr.strip() if title_attr else cleaned

            except Exception as exc:  # noqa: BLE001
                logger.debug("Date selector '%s' failed: %s", selector, exc)
                continue

        if fallback:
            logger.debug("No date-like candidate matched; using fallback: %s", fallback)
            return fallback

        return "Unknown date"

    def _is_repost(self, container: Locator) -> bool:
        """Detects LinkedIn's "X reposted this" banner, which marks a
        container as someone else's original post being shared rather
        than a post authored by this page itself.
        """
        header_found = False

        for selector in self.cfg.REPOST_INDICATOR_SELECTORS:
            try:
                header = container.locator(selector).first
                if header.count() == 0:
                    continue

                header_found = True
                header_text = header.inner_text().strip()

                if header_text and _REPOST_PATTERN.search(header_text):
                    return True

            except Exception as exc:  # noqa: BLE001
                logger.debug("Repost selector '%s' failed: %s", selector, exc)
                continue

        if header_found:
            return False

        # No dedicated header element matched; fall back to checking the
        # very start of the container's text, since the repost banner
        # (when present) always renders before the actor block.
        try:
            leading_text = container.inner_text()[:120]
            return bool(_REPOST_PATTERN.search(leading_text))
        except Exception:
            return False

    def _is_noise(self, line: str) -> bool:
        """Flags short UI-chrome lines (Like, Comment, Share, ...)."""
        normalized = line.strip().lower()
        if not normalized:
            return True
        if len(normalized) <= 2:
            return True
        # Pure numbers (like counts: "42", "1.2K") are noise.
        if normalized.replace(",", "").replace(".", "").replace("k", "").isdigit():
            return True
        return normalized in self.cfg.NOISE_TEXT_TOKENS

    def _extract_text(self, container):

        selectors = [
            ".update-components-text",
            ".update-components-update-v2__commentary",
            ".break-words",
            ".tvm-parent-container",
        ]

        for selector in selectors:
            try:
                locator = container.locator(selector)

                if locator.count() == 0:
                    continue

                text = locator.first.inner_text().strip()

                if len(text) > 20:
                    return text

            except Exception:
                pass

        try:
            return container.inner_text()
        except Exception:
            return ""

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @retry(exceptions=(Exception,))
    def extract_all_visible_posts(self) -> List[Post]:
        """
        Extract every currently loaded post.

        - Extracts text + date
        - Removes duplicates
        - Skips empty posts
        - Logs progress for debugging
        """

        containers = self._find_post_containers()
        total = containers.count()

        logger.info("=" * 80)
        logger.info("Detected %d potential post containers.", total)
        logger.info("=" * 80)

        results: List[Post] = []

        for i in range(total):

            logger.info("-" * 80)
            logger.info("Processing container %d/%d", i + 1, total)

            try:
                container = containers.nth(i)

                if self._is_repost(container):
                    logger.info("Skipped: repost (not an original post).")
                    continue

                text = self._extract_text(container)

                if not text:
                    logger.info("Skipped: empty text.")
                    continue

                text = text.strip()

                if len(text) < 20:
                    logger.info("Skipped: text too short.")
                    continue

                date = self._extract_date(container)

                post = Post(
                    date=date,
                    text=text,
                )

                fingerprint = post.fingerprint()

                if fingerprint in self._seen_fingerprints:
                    logger.info("Skipped: duplicate post.")
                    continue

                self._seen_fingerprints.add(fingerprint)
                results.append(post)

                logger.info("✓ Saved Post %d", len(results))
                logger.info("Date: %s", date)
                logger.info("Preview:\n%s", text[:500])

            except Exception as e:
                logger.exception(
                    "Failed while processing container %d: %s",
                    i + 1,
                    e,
                )

        logger.info("=" * 80)
        logger.info("Extraction complete.")
        logger.info("Unique posts extracted: %d", len(results))
        logger.info("=" * 80)

        return results