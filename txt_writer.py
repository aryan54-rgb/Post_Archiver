"""
txt_writer.py
-------------

Writes extracted posts into a plain UTF-8 text file.
"""

import logging
from pathlib import Path
from typing import List

from post_extractor import Post

logger = logging.getLogger(__name__)


def write_posts_to_txt(posts: List[Post], output_path: Path) -> None:
    """
    Writes posts into a plain text file.

    Format:

    ================================================================================
    POST 1

    Date:
    ...

    Text:
    ...

    ================================================================================
    """

    with open(output_path, "w", encoding="utf-8") as f:

        f.write("LinkedIn Posts Archive\n")
        f.write("=" * 80)
        f.write("\n\n")

        for index, post in enumerate(posts, start=1):

            f.write("=" * 80 + "\n")
            f.write(f"POST {index}\n")
            f.write("=" * 80 + "\n\n")

            f.write(f"Date: {post.date}\n\n")

            f.write("Text:\n")
            f.write(post.text.strip())
            f.write("\n\n")

        f.write("=" * 80 + "\n")
        f.write(f"Total Posts: {len(posts)}\n")

    logger.info("Saved %d posts to %s", len(posts), output_path)