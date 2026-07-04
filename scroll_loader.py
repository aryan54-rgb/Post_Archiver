"""
scroll_loader.py
-----------------
Scrolls the page to trigger lazy-loading of additional posts, stopping
once no new content appears for a configurable number of consecutive
attempts.
"""

import logging

from playwright.sync_api import Page

from config import Config

logger = logging.getLogger(__name__)


def scroll_until_stable(page: Page, cfg: Config, count_posts_fn) -> None:
    """Scrolls the page repeatedly until the post count stops growing.

    Args:
        page: the Playwright page to scroll.
        cfg: tool configuration (scroll pause, step size, thresholds).
        count_posts_fn: a zero-arg callable that returns the current
            number of distinct posts visible/loaded in the DOM. Passed
            in rather than imported to keep this module decoupled from
            the extraction logic.
    """
    previous_count = -1
    stable_rounds = 0
    round_number = 0

    while stable_rounds < cfg.MAX_SCROLL_ATTEMPTS_NO_GROWTH:
        round_number += 1
        page.mouse.wheel(0, cfg.SCROLL_STEP_PX)
        page.wait_for_timeout(cfg.SCROLL_PAUSE_MS)

        current_count = count_posts_fn()
        logger.info(
            "Scroll round %d: %d posts detected so far.",
            round_number, current_count,
        )

        if current_count <= previous_count:
            stable_rounds += 1
        else:
            stable_rounds = 0

        previous_count = current_count

    logger.info(
        "Stopped scrolling: no new posts after %d consecutive attempts.",
        cfg.MAX_SCROLL_ATTEMPTS_NO_GROWTH,
    )
