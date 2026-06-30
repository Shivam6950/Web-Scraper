"""Unit tests for QuotesParser and NewsParser, using mock HTML fixtures."""

import unittest

from scraper.parser import QuotesParser, NewsParser, get_parser


QUOTES_HTML_FIXTURE = """
<html><body>
<div class="quote">
    <span class="text">"The world as we have created it is a process of our thinking."</span>
    <small class="author">Albert Einstein</small>
    <div class="tags">
        <a class="tag">change</a>
        <a class="tag">deep-thoughts</a>
    </div>
</div>
<div class="quote">
    <span class="text">"It is our choices that show what we truly are."</span>
    <small class="author">J.K. Rowling</small>
    <div class="tags">
        <a class="tag">choices</a>
    </div>
</div>
</body></html>
"""

QUOTES_HTML_MALFORMED = """
<html><body>
<div class="quote">
    <span class="text">"Missing author quote"</span>
</div>
</body></html>
"""

QUOTES_HTML_EMPTY = "<html><body><p>No quotes here</p></body></html>"

NEWS_HTML_FIXTURE = """
<html><body>
<table>
<tr class="athing">
    <td><span class="rank">1.</span></td>
    <td><span class="titleline"><a href="https://example.com/a">First Headline</a></span></td>
</tr>
<tr>
    <td class="subtext">
        <span class="score" id="score_1">142 points</span>
        <a href="item?id=1">87&nbsp;comments</a>
    </td>
</tr>
<tr class="athing">
    <td><span class="rank">2.</span></td>
    <td><span class="titleline"><a href="https://example.com/b">Second Headline</a></span></td>
</tr>
<tr>
    <td class="subtext">
        <span class="score" id="score_2">58 points</span>
        <a href="item?id=2">discuss</a>
    </td>
</tr>
</table>
</body></html>
"""

NEWS_HTML_NO_SUBTEXT = """
<html><body>
<table>
<tr class="athing">
    <td><span class="rank">1.</span></td>
    <td><span class="titleline"><a href="https://example.com/job">Job Posting (No Score)</a></span></td>
</tr>
</table>
</body></html>
"""

NEWS_HTML_EMPTY = "<html><body><p>No stories</p></body></html>"


class TestQuotesParser(unittest.TestCase):
    def setUp(self):
        self.parser = QuotesParser()

    def test_parses_quotes_correctly(self):
        records = self.parser.parse(QUOTES_HTML_FIXTURE)
        self.assertEqual(len(records), 2)

        first = records[0]
        self.assertEqual(first["author"], "Albert Einstein")
        self.assertIn("world as we have created it", first["text"])
        self.assertIn("change", first["tags"])
        self.assertIn("deep-thoughts", first["tags"])

        second = records[1]
        self.assertEqual(second["author"], "J.K. Rowling")
        self.assertEqual(second["tags"], "choices")

    def test_skips_malformed_block_missing_author(self):
        records = self.parser.parse(QUOTES_HTML_MALFORMED)
        self.assertEqual(records, [])

    def test_empty_page_returns_empty_list(self):
        records = self.parser.parse(QUOTES_HTML_EMPTY)
        self.assertEqual(records, [])

    def test_page_url_format(self):
        self.assertEqual(self.parser.page_url(3), "https://quotes.toscrape.com/page/3/")


class TestNewsParser(unittest.TestCase):
    def setUp(self):
        self.parser = NewsParser()

    def test_parses_headlines_correctly(self):
        records = self.parser.parse(NEWS_HTML_FIXTURE)
        self.assertEqual(len(records), 2)

        self.assertEqual(records[0]["headline"], "First Headline")
        self.assertEqual(records[0]["link"], "https://example.com/a")
        self.assertEqual(records[0]["rank"], "1")
        self.assertEqual(records[0]["points"], 142)
        self.assertEqual(records[0]["comments"], 87)

        self.assertEqual(records[1]["headline"], "Second Headline")
        self.assertEqual(records[1]["rank"], "2")
        self.assertEqual(records[1]["points"], 58)
        # "discuss" link means zero comments so far, not missing data
        self.assertEqual(records[1]["comments"], 0)

    def test_story_with_no_subtext_defaults_to_zero(self):
        # Some rows (e.g. job postings) have no following subtext row at all
        records = self.parser.parse(NEWS_HTML_NO_SUBTEXT)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["points"], 0)
        self.assertEqual(records[0]["comments"], 0)

    def test_empty_page_returns_empty_list(self):
        records = self.parser.parse(NEWS_HTML_EMPTY)
        self.assertEqual(records, [])

    def test_page_url_format(self):
        self.assertEqual(self.parser.page_url(1), "https://news.ycombinator.com/news")
        self.assertEqual(self.parser.page_url(2), "https://news.ycombinator.com/news?p=2")


class TestGetParser(unittest.TestCase):
    def test_get_parser_returns_correct_type(self):
        self.assertIsInstance(get_parser("quotes"), QuotesParser)
        self.assertIsInstance(get_parser("news"), NewsParser)

    def test_get_parser_unknown_source_raises(self):
        with self.assertRaises(ValueError):
            get_parser("unknown-source")


if __name__ == "__main__":
    unittest.main()
