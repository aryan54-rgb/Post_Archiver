"""
browser_session.py
-------------------
Handles launching Chrome with a persistent profile, pausing for manual
login, and exposing a ready-to-use Playwright page.

Using a persistent user-data-dir means that once you log in the first
time, subsequent runs will usually keep you logged in (same as a normal
Chrome profile).
"""

import logging
from contextlib import contextmanager
from pathlib import Path
import time

from playwright.sync_api import sync_playwright, BrowserContext, Page

from config import Config

logger = logging.getLogger(__name__)


class BrowserSession:
    """Wraps Playwright's launch/teardown lifecycle for a persistent
    Chrome context, so the rest of the app only deals with a `Page`.
    """

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._playwright = None
        self._context: BrowserContext | None = None

    def __enter__(self) -> Page:
        self._playwright = sync_playwright().start()

        user_data_dir = Path(self.cfg.USER_DATA_DIR).resolve()
        user_data_dir.mkdir(parents=True, exist_ok=True)

        logger.info("Launching Chrome (persistent profile at %s)...", user_data_dir)
        self._context = self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=self.cfg.HEADLESS,
            channel="chrome",  # Uses real installed Chrome rather than bundled Chromium.
            viewport={"width": 1366, "height": 900},
        )
        self._context.set_default_navigation_timeout(self.cfg.NAVIGATION_TIMEOUT_MS)

        page = self._context.pages[0] if self._context.pages else self._context.new_page()

        page.goto(
            self.cfg.TARGET_URL,
            wait_until="domcontentloaded"
        )

        return page

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._context:
            self._context.close()
        if self._playwright:
            self._playwright.stop()
        logger.info("Browser closed.")


def wait_until_ready(page: Page, cfg: Config) -> None:
    """
    Open LinkedIn and wait until the user presses ENTER.
    """

    page.goto(
        cfg.TARGET_URL,
        wait_until="domcontentloaded"
    )

    print("\n" + "=" * 70)
    print("If LinkedIn asks you to log in, do it in the browser.")
    print("After you can see the KIF page, come back here.")
    input("Press ENTER to continue...")