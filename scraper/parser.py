"""Source-specific HTML parsers using BeautifulSoup.

Each parser exposes a `parse(html: str) -> list[dict]` method and returns
records with a consistent schema for its source type.
"""

import logging
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class ParseError(Exception):
    """Raised when HTML cannot be parsed into the expected structure."""
    pass


class QuotesParser:
    """Parses quote pages from quotes.toscrape.com.

    Target site structure (as of writing):
        <div class="quote">
            <span class="text">"..."</span>
            <small class="author">Name</small>
            <div class="tags"><a class="tag">tag1</a>...</div>
        </div>
    """

    SOURCE_NAME = "quotes"
    BASE_URL = "https://quotes.toscrape.com"

    def page_url(self, page: int) -> str:
        return f"{self.BASE_URL}/page/{page}/"

    def parse(self, html: str) -> list:
        """Parse a quotes page into a list of record dicts.

        Returns an empty list if no quote blocks are found (e.g. last page,
        or a malformed/empty page) rather than raising.
        """
        soup = BeautifulSoup(html, "lxml")
        quote_blocks = soup.find_all("div", class_="quote")

        records = []
        for block in quote_blocks:
            text_el = block.find("span", class_="text")
            author_el = block.find("small", class_="author")
            tag_els = block.find_all("a", class_="tag")

            if text_el is None or author_el is None:
                logger.warning("Skipping malformed quote block: missing text or author")
                continue

            records.append({
                "text": text_el.get_text(strip=True).strip('"\u201c\u201d'),
                "author": author_el.get_text(strip=True),
                "tags": ", ".join(t.get_text(strip=True) for t in tag_els),
            })

        return records


class NewsParser:
    """Parses headline listings from a Hacker-News-style public source.

    Target site structure (Hacker News front page, as of writing):
        <tr class="athing">
            <span class="rank">1.</span>
            <span class="titleline"><a href="...">Headline</a></span>
        </tr>
        <tr>  <!-- the very next row holds score/comment metadata -->
            <td class="subtext">
                <span class="score" id="score_...">142 points</span>
                ...
                <a href="item?id=...">87&nbsp;comments</a>
            </td>
        </tr>

    Some stories (e.g. job postings) have no score/comments at all — those
    fields are left as 0 rather than raising, since "no score yet" is a
    valid real-world state, not malformed data.
    """

    SOURCE_NAME = "news"
    BASE_URL = "https://news.ycombinator.com"

    def page_url(self, page: int) -> str:
        if page <= 1:
            return f"{self.BASE_URL}/news"
        return f"{self.BASE_URL}/news?p={page}"

    @staticmethod
    def _extract_number(text: str) -> int:
        """Pull the leading integer out of strings like '142 points' or '87 comments'."""
        if not text:
            return 0
        digits = "".join(c for c in text.split()[0] if c.isdigit())
        return int(digits) if digits else 0

    def parse(self, html: str) -> list:
        """Parse a news listing page into a list of record dicts.

        Returns an empty list if no story rows are found.
        """
        soup = BeautifulSoup(html, "lxml")
        rows = soup.find_all("tr", class_="athing")

        records = []
        for row in rows:
            rank_el = row.find("span", class_="rank")
            title_el = row.find("span", class_="titleline")

            if title_el is None:
                logger.warning("Skipping malformed news row: missing titleline")
                continue

            link_el = title_el.find("a")
            headline = link_el.get_text(strip=True) if link_el else title_el.get_text(strip=True)
            link = link_el.get("href", "") if link_el else ""
            rank = rank_el.get_text(strip=True).rstrip(".") if rank_el else ""

            # Score and comment count live in the *next* sibling row's subtext cell.
            points = 0
            comments = 0
            subtext_row = row.find_next_sibling("tr")
            if subtext_row is not None:
                subtext = subtext_row.find("td", class_="subtext")
                if subtext is not None:
                    score_el = subtext.find("span", class_="score")
                    if score_el is not None:
                        points = self._extract_number(score_el.get_text(strip=True))

                    # The comments link is the last <a> in subtext whose text
                    # ends in "comment(s)"; "discuss" means zero comments so far.
                    for a in subtext.find_all("a"):
                        link_text = a.get_text(strip=True)
                        if "comment" in link_text:
                            comments = self._extract_number(link_text)
                            break

            records.append({
                "headline": headline,
                "link": link,
                "rank": rank,
                "points": points,
                "comments": comments,
            })

        return records


PARSERS = {
    QuotesParser.SOURCE_NAME: QuotesParser,
    NewsParser.SOURCE_NAME: NewsParser,
}


def get_parser(source: str):
    """Return an instantiated parser for the given source name.

    Raises ValueError if the source is unknown.
    """
    parser_cls = PARSERS.get(source)
    if parser_cls is None:
        valid = ", ".join(PARSERS.keys())
        raise ValueError(f"Unknown source '{source}'. Valid sources: {valid}")
    return parser_cls()
