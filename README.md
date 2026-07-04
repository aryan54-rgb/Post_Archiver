# Post Archiver

A local browser automation tool that helps you archive content you can
already see in your browser after logging into a website yourself. It
runs entirely on your machine — nothing is sent anywhere else.

It opens a real Chrome window, lets **you** log in manually, then scrolls
through a page you specify, extracts visible post text and dates, removes
duplicates, and saves everything into a Word document (one post per page).

## How it works

1. Launches Chrome with a persistent local profile (so your login can
   persist across runs, just like a normal Chrome profile).
2. Pauses and waits for you to press ENTER in the terminal once you've
   logged in / are ready.
3. Navigates to the URL configured in `config.py`.
4. Scrolls the page repeatedly to trigger lazy-loading, stopping once a
   few consecutive scrolls produce no new posts.
5. For each loaded post, extracts the visible date and the visible body
   text, while filtering out short UI-chrome lines (Like, Comment,
   Share, reaction counts, etc.).
6. De-duplicates posts by a content fingerprint (a hash of normalized
   text), independent of date formatting.
7. Writes the result to a `.docx` file, one post per page, in the
   format:

   ```
   Post 1
   Date: ...
   Text: ...
   ```

## Requirements

- Python 3.12+
- Google Chrome installed locally (the tool launches the real Chrome
  via Playwright's `channel="chrome"`, not the bundled Chromium)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
playwright install chrome
```

## Configuration

Open `config.py` and set:

```python
TARGET_URL: str = "https://example.com/your-feed-or-profile-url"
```

Everything else (scroll timing, retry counts, output path, selector
strategies) is also configurable in that same file — no need to touch
the rest of the code for routine tweaks.

## Usage

```bash
python main.py
```

1. A Chrome window opens.
2. Log in manually (or just navigate) in that window.
3. Return to the terminal and press **ENTER**.
4. The tool navigates to `TARGET_URL`, scrolls to load content, and
   extracts posts — you can keep browsing normally while it works.
5. When scrolling stabilizes (no new posts for a few attempts), it
   writes `archive_output.docx` (or your configured `OUTPUT_PATH`).

## Project structure

```
post_archiver/
├── config.py           # All tunable settings (URL, timeouts, selectors)
├── browser_session.py  # Chrome launch + manual-login pause
├── scroll_loader.py     # Infinite-scroll handling
├── post_extractor.py   # Multi-strategy post/date extraction + de-dup
├── docx_writer.py       # Word document generation
├── retry.py              # Generic retry decorator for transient failures
├── main.py               # Orchestrates the full workflow
├── requirements.txt
└── README.md
```

## Design notes

- **No hardcoded brittle CSS classes.** `post_extractor.py` tries a
  prioritized list of generic/semantic selectors (`article`,
  `[role='article']`, `[data-testid*='post']`, etc.) and uses whichever
  one actually matches content on the current page. If a site you use
  doesn't match any of these, add a selector to
  `Config.POST_CONTAINER_SELECTORS` — no other code changes needed.
- **Noise filtering** removes short UI-chrome lines (Like, Share,
  Comment, pure reaction-count numbers, etc.) by content rather than by
  button class, since those vary a lot between sites.
- **Retries** wrap navigation and extraction calls to absorb transient
  issues (slow renders, brief network blips) without failing the whole
  run.
- **De-duplication** uses a SHA-256 fingerprint of normalized post
  text, so the same post appearing twice (e.g. due to feed reordering
  during scroll) is only kept once.

## Adapting to a new site

If posts aren't being detected on a particular site:

1. Open the page in Chrome DevTools and inspect the markup around one
   post.
2. Add a selector that matches the repeating post container to
   `Config.POST_CONTAINER_SELECTORS` (most specific/stable first).
3. If the date isn't found, add a selector to `Config.TIME_SELECTORS`.

## Responsible use

This tool only automates what you can already see in your own logged-in
browser session — it does not bypass authentication, captchas, or any
access controls. Use it only on content you're authorized to access and
archive, and in accordance with the target site's terms of service.
