"""
main.py
-------
Entry point. Orchestrates the full workflow:

1. Launch Chrome (persistent profile).
2. Pause for manual login.
3. Navigate to the configured URL.
4. Scroll to load all posts.
5. Extract + de-duplicate posts.
6. Write results to a Word document.

Run with:
    python main.py
"""

import logging
import sys
from pathlib import Path
from browser_session import BrowserSession, wait_until_ready
from config import Config
from txt_writer import write_posts_to_txt
from post_extractor import PostExtractor
from retry import retry
from scroll_loader import scroll_until_stable

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main")


@retry(exceptions=(Exception,))
def _navigate(page, url: str) -> None:
    """Navigates to the target URL, retrying on transient failures
    (e.g. brief network errors, slow initial render).
    """
    logger.info("Navigating to %s", url)
    page.goto(url, wait_until="domcontentloaded")


def run(cfg: Config) -> None:
    with BrowserSession(cfg) as page:
        wait_until_ready(page, cfg)

        extractor = PostExtractor(page, cfg)

        logger.info("Scrolling to load all posts. Browse normally if you like; "
                    "the tool will keep scrolling until no new posts appear.")
        scroll_until_stable(page, cfg, extractor.current_post_count)

        logger.info("Extracting posts...")
        posts = extractor.extract_all_visible_posts()
        logger.info("Extracted %d unique posts.", len(posts))

        if not posts:
            logger.warning(
                "No posts were extracted. The site's markup may not match "
                "any of the configured selectors in config.py — consider "
                "adding a selector that fits this site."
            )

        write_posts_to_txt(posts, Path("posts.txt"))
        logger.info("Done. Output written to: %s", cfg.OUTPUT_PATH.resolve())


if __name__ == "__main__":
    config = Config()
    try:
        run(config)
    except KeyboardInterrupt:
        logger.info("Interrupted by user. Exiting.")
        sys.exit(1)
    except Exception:
        import traceback

        traceback.print_exc()

        input("\nPress ENTER to exit...")

        raise
