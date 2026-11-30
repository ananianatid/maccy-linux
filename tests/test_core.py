import itertools
import random
import tempfile
import unittest
from pathlib import Path

from maccy_linux import pins
from maccy_linux.history import History
from maccy_linux.search import search, fuzzy_match
from maccy_linux.settings import Settings
from maccy_linux.sorter import sort_items
from maccy_linux.storage import HistoryItem, Storage, TEXT_TYPE, PNG_TYPE, URI_LIST_TYPE


def text_item(text, **kw):
    return HistoryItem(contents={TEXT_TYPE: text.encode()}, title=text, **kw)


class Env(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.clock = itertools.count(1000)
        self.settings = Settings(self.dir / "settings.json")
        self.storage = Storage(self.dir / "history.db")
        self.history = History(self.storage, self.settings, now=lambda: next(self.clock))

    def tearDown(self):
        self.storage.close()
        self.tmp.cleanup()

    def reload(self):
        self.storage.close()
        self.settings = Settings(self.dir / "settings.json")
        self.storage = Storage(self.dir / "history.db")
        self.history = History(self.storage, self.settings, now=lambda: next(self.clock))


class TestSettings(Env):
    def test_persist_and_type_check(self):
        self.settings["historySize"] = 42
        (self.dir / "other.json").write_text('{"historySize": "bad", "pinTo": "bottom"}')
        self.assertEqual(Settings(self.dir / "settings.json")["historySize"], 42)
        other = Settings(self.dir / "other.json")
        self.assertEqual(other["historySize"], 200)
        self.assertEqual(other["pinTo"], "bottom")


class TestHistory(Env):
    def titles(self):
        return [i.title for i in self.history.sorted()]

    def test_add_orders_newest_first_and_persists(self):
        for t in ("a", "b", "c"):
            self.history.add(text_item(t))
        self.assertEqual(self.titles(), ["c", "b", "a"])
        self.reload()
        self.assertEqual(self.titles(), ["c", "b", "a"])

    def test_duplicate_bumps_existing(self):
        first = self.history.add(text_item("a"))
        self.history.add(text_item("b"))
        again = self.history.add(text_item("a"))
        self.assertIs(again, first)
        self.assertEqual(first.number_of_copies, 2)
        self.assertEqual(self.titles(), ["a", "b"])
        self.assertEqual(len(self.storage.load()), 2)

    def test_reannounce_of_newest_is_not_counted(self):
        self.history.now = lambda: 5000.0
        first = self.history.add(text_item("a"))
        self.history.now = lambda: 5001.0
        self.history.add(text_item("a"))
        self.assertEqual(first.number_of_copies, 1)
        self.history.now = lambda: 5003.5
        self.history.add(text_item("a"))
        self.assertEqual(first.number_of_copies, 2)

    def test_richer_existing_supersedes_plain(self):
        rich = HistoryItem(contents={TEXT_TYPE: b"x", "text/html": b"<b>x</b>"})
        self.history.add(rich)
        self.history.add(text_item("x"))
        self.assertEqual(len(self.history.items), 1)

    def test_limit_size_keeps_pins(self):
        self.settings["historySize"] = 2
        pinned = self.history.add(text_item("p"))
        self.history.toggle_pin(pinned)
        for t in ("a", "b", "c"):
            self.history.add(text_item(t))
        self.assertEqual(self.titles(), ["p", "c", "b"])

    def test_pin_unpin_and_order(self):
        a = self.history.add(text_item("a"))
        b = self.history.add(text_item("b"))
        self.history.toggle_pin(a)
        self.history.toggle_pin(b)
        self.assertIn(a.pin, pins.SUPPORTED_PINS)
        self.assertNotEqual(a.pin, b.pin)
        self.assertEqual([i.title for i in self.history.pinned], ["a", "b"])
        self.history.move_pin(b, -1)
        self.assertEqual([i.title for i in self.history.pinned], ["b", "a"])
        self.settings["pinTo"] = "bottom"
        self.history.add(text_item("c"))
        self.assertEqual(self.titles(), ["c", "b", "a"])
        self.history.toggle_pin(a)
        self.assertIsNone(a.pin)
        self.assertEqual(self.settings["pinOrder"], [b.pin])

    def test_set_pin_rejects_taken_and_reserved(self):
        a = self.history.add(text_item("a"))
        b = self.history.add(text_item("b"))
        self.assertTrue(self.history.set_pin(a, "k"))
        self.assertFalse(self.history.set_pin(b, "k"))
        self.assertFalse(self.history.set_pin(b, "v"))
        self.assertTrue(self.history.set_pin(a, "m"))
        self.assertEqual(self.settings["pinOrder"], ["m"])
        self.reload()
        self.assertEqual(self.history.by_pin("m").title, "a")

    def test_no_pin_when_all_taken(self):
        items = [self.history.add(text_item(str(n))) for n in range(len(pins.SUPPORTED_PINS) + 1)]
        for item in items:
            self.history.toggle_pin(item)
        self.assertIsNone(items[-1].pin)

    def test_clear_keeps_pins_clear_all_removes(self):
        a = self.history.add(text_item("a"))
        self.history.add(text_item("b"))
        self.history.toggle_pin(a)
        self.history.clear()
        self.assertEqual(self.titles(), ["a"])
        self.history.clear_all()
        self.assertEqual(self.titles(), [])
        self.assertEqual(self.settings["pinOrder"], [])

    def test_delete(self):
        a = self.history.add(text_item("a"))
        self.history.delete(a)
        self.reload()
        self.assertEqual(self.history.items, [])

    def test_sort_modes(self):
        a = self.history.add(text_item("a"))
        self.history.add(text_item("b"))
        self.history.add(text_item("a"))  # a: 2 copies, newest
        self.history.add(text_item("c"))
        self.settings["sortBy"] = "firstCopiedAt"
        self.assertEqual(self.titles(), ["c", "b", "a"])
        self.settings["sortBy"] = "numberOfCopies"
        self.assertEqual(self.titles()[0], "a")
        self.assertEqual(a.number_of_copies, 2)

    def test_titles_for_files_and_images(self):
        f = self.history.add(HistoryItem(contents={URI_LIST_TYPE: b"file:///tmp/a%20b.txt\r\n"}))
        self.assertEqual(f.title, "/tmp/a b.txt")
        img = self.history.add(HistoryItem(contents={PNG_TYPE: b"\x89PNG"}))
        self.assertEqual(img.title, "")
        self.reload()
        self.assertEqual({i.title for i in self.history.items}, {"/tmp/a b.txt", ""})


class TestSearch(unittest.TestCase):
    items = [text_item(t) for t in ("Hello World", "foo bar", "hello.txt", "Bonjour")]

    def titles(self, results):
        return [r.item.title for r in results]

    def test_empty_query_returns_all(self):
        self.assertEqual(len(search("", self.items)), 4)

    def test_exact_case_insensitive_with_range(self):
        results = search("HELLO", self.items, "exact")
        self.assertEqual(self.titles(results), ["Hello World", "hello.txt"])
        self.assertEqual(results[0].ranges, [(0, 5)])
        self.assertEqual(self.titles(search(".", self.items, "exact")), ["hello.txt"])

    def test_regexp_case_sensitive_and_invalid(self):
        self.assertEqual(self.titles(search("^h.*txt$", self.items, "regexp")), ["hello.txt"])
        self.assertEqual(search("(", self.items, "regexp"), [])

    def test_fuzzy(self):
        results = search("hwld", self.items, "fuzzy")
        self.assertEqual(self.titles(results), ["Hello World"])
        self.assertEqual(search("zzz", self.items, "fuzzy"), [])
        score, ranges = fuzzy_match("bar", "foo bar")
        self.assertEqual(ranges, [(4, 7)])
        self.assertLess(score, fuzzy_match("bar", "b-a-r")[0])

    def test_mixed_falls_through(self):
        self.assertEqual(self.titles(search("bonj", self.items, "mixed")), ["Bonjour"])
        self.assertEqual(self.titles(search("^foo", self.items, "mixed")), ["foo bar"])
        self.assertEqual(self.titles(search("bnjr", self.items, "mixed")), ["Bonjour"])


class TestPins(unittest.TestCase):
    def test_reserved_keys_excluded(self):
        for key in "acvxzqw,":
            self.assertNotIn(key, pins.SUPPORTED_PINS)

    def test_sorted_letters_first(self):
        self.assertEqual(pins.sorted_pins(["/", "b", "[", "a"]), ["a", "b", "/", "["])

    def test_reconcile(self):
        self.assertEqual(pins.reconcile_order(["b", "x", "b"], ["d", "b"]), ["b", "d"])

    def test_random_available(self):
        taken = set(pins.SUPPORTED_PINS) - {"k"}
        self.assertEqual(pins.random_available_pin(taken, random.Random(1)), "k")
        self.assertIsNone(pins.random_available_pin(pins.SUPPORTED_PINS))

    def test_sort_items_unknown_pins_appended(self):
        a, b = text_item("a", pin="b"), text_item("b", pin="d")
        self.assertEqual(sort_items([a, b], pin_order=["d"]), [b, a])


if __name__ == "__main__":
    unittest.main()
