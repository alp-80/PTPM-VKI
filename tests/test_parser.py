import unittest
from pathlib import Path
from unittest import mock

import requests

from src.database import MAX_MESSAGE_LENGTH, DatabaseRepository
from src.parser import ForumParser, ParserError

FIXTURE = Path(__file__).parent / "file" / "sample_page.html"


def load_fixture():
    return FIXTURE.read_text(encoding="utf-8")


class FakeResponse:
    def __init__(self, text, status_code=200):
        self.text = text
        self.status_code = status_code
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class ParseHtmlTest(unittest.TestCase):
    def setUp(self):
        self.parser = ForumParser()
        self.html = load_fixture()

    def test_all_complete_posts(self):
        ids = [p["id"] for p in self.parser.parse_html(self.html)]
        self.assertEqual(ids, [42, 77, 128, 999])

    def test_author_and_message(self):
        posts = self.parser.parse_html(self.html)
        self.assertEqual(posts[0]["name"], "neo")
        self.assertIn("<b>Матрицу</b>", posts[0]["message"])
        self.assertEqual(posts[1]["name"], "Тринити")
        self.assertEqual(posts[1]["message"], "Красная или синяя?")

    def test_inner_html_kept(self):
        posts = {p["id"]: p for p in self.parser.parse_html(self.html)}
        self.assertIn('class="quote"', posts[128]["message"])

    def test_id_from_permalink(self):
        posts = {p["id"]: p for p in self.parser.parse_html(self.html)}
        self.assertIn(999, posts)
        self.assertEqual(posts[999]["name"], "Смит")

    def test_skip_no_author(self):
        ids = [p["id"] for p in self.parser.parse_html(self.html)]
        self.assertNotIn(13, ids)

    def test_empty_raises(self):
        with self.assertRaises(ParserError):
            self.parser.parse_html("   ")


class ParsePageTest(unittest.TestCase):
    URL = "https://forum.example.com/topic/1"

    def setUp(self):
        self.parser = ForumParser(timeout=5)
        self.html = load_fixture()

    @mock.patch("requests.Session.get")
    def test_headers_and_parse(self, mock_get):
        mock_get.return_value = FakeResponse(self.html)
        posts = self.parser.parse_page(self.URL)
        self.assertEqual(len(posts), 4)
        args, kwargs = mock_get.call_args
        self.assertEqual(args[0], self.URL)
        self.assertIn("Mozilla", kwargs["headers"]["User-Agent"])
        self.assertEqual(kwargs["timeout"], 5)

    @mock.patch("requests.Session.get")
    def test_network_error(self, mock_get):
        mock_get.side_effect = requests.ConnectionError("boom")
        with self.assertRaises(ParserError):
            self.parser.parse_page(self.URL)

    @mock.patch("requests.Session.get")
    def test_http_error(self, mock_get):
        mock_get.return_value = FakeResponse("err", status_code=500)
        with self.assertRaises(ParserError):
            self.parser.parse_page(self.URL)


class SaveToDbTest(unittest.TestCase):
    def setUp(self):
        self.parser = ForumParser()
        self.repo = DatabaseRepository(":memory:")
        self.posts = self.parser.parse_html(load_fixture())

    def tearDown(self):
        self.repo.close()

    def test_all(self):
        self.assertEqual(self.parser.save_to_db(self.posts, self.repo), 4)
        self.assertEqual(self.repo.get_by_id(42)["name"], "neo")
        self.assertEqual(len(self.repo.get_all()), 4)

    def test_duplicates_skipped(self):
        self.parser.save_to_db(self.posts, self.repo)
        self.assertEqual(self.parser.save_to_db(self.posts, self.repo), 0)

    def test_invalid_skipped(self):
        broken = [{"id": 1, "name": "a", "message": "x" * (MAX_MESSAGE_LENGTH + 1)}]
        self.assertEqual(self.parser.save_to_db(broken, self.repo), 0)


if __name__ == "__main__":
    unittest.main()