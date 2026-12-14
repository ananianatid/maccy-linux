import functools
import unittest
from types import SimpleNamespace

from gi.repository import Gdk

from maccy_linux.app import MaccyApp
from maccy_linux.ui.popup import Popup


class TestPopupSelect(unittest.TestCase):
    def test_enter_copies_through_real_app_handler(self):
        copied = []
        app = SimpleNamespace(
            watcher=SimpleNamespace(copy=lambda item, plain: copied.append((item, plain))),
            history=SimpleNamespace(bump=lambda item: None),
        )
        popup = SimpleNamespace(
            settings={"pasteByDefault": False, "removeFormattingByDefault": False},
            close_popup=lambda: None,
            on_select=functools.partial(MaccyApp._on_select, app),
        )
        Popup.select(popup, "item", Gdk.ModifierType(0))
        self.assertEqual(copied, [("item", False)])


if __name__ == "__main__":
    unittest.main()
