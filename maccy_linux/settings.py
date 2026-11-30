"""JSON-backed preferences mirroring Maccy's Defaults keys."""
import json
import os
from pathlib import Path

DEFAULTS = {
    # General
    "searchMode": "exact",              # exact | fuzzy | regexp | mixed
    "pasteByDefault": False,
    "removeFormattingByDefault": False,
    "notifyOnCopy": False,
    # Storage
    "historySize": 200,
    "sortBy": "lastCopiedAt",           # lastCopiedAt | firstCopiedAt | numberOfCopies
    "storeText": True,
    "storeImages": True,
    "storeFiles": True,
    # Appearance
    "pinTo": "top",                     # top | bottom
    "highlightMatch": "bold",           # bold | italic | underline | color
    "showSearch": True,
    "showFooter": True,
    "showInStatusBar": True,
    "showSpecialSymbols": True,
    "imageMaxHeight": 40,
    "windowWidth": 450,
    "windowHeight": 600,
    # Ignore
    "ignoreEvents": False,
    "ignoreOnlyNextEvent": False,
    "ignoreRegexp": [],
    "ignoredMimeTypes": [
        "x-kde-passwordManagerHint",
        "application/x-maccy-ignore",
    ],
    # Advanced
    "clearOnQuit": False,
    "clearSystemClipboard": False,
    # Internal
    "pinOrder": [],
}


class Settings:
    def __init__(self, path: Path | None = None):
        if path is None:
            from .paths import config_dir
            path = config_dir() / "settings.json"
        self.path = Path(path)
        self._values = dict(DEFAULTS)
        self._listeners = []
        self._load()

    def _load(self):
        try:
            stored = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return
        if isinstance(stored, dict):
            for key, value in stored.items():
                if key in DEFAULTS and type(value) is type(DEFAULTS[key]):
                    self._values[key] = value

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._values, indent=2, ensure_ascii=False))
        os.replace(tmp, self.path)

    def __getitem__(self, key):
        value = self._values[key]
        return list(value) if isinstance(value, list) else value

    def __setitem__(self, key, value):
        if key not in DEFAULTS:
            raise KeyError(key)
        if self._values[key] == value:
            return
        self._values[key] = value
        self._save()
        for listener in list(self._listeners):
            listener(key, value)

    def connect(self, listener):
        self._listeners.append(listener)
