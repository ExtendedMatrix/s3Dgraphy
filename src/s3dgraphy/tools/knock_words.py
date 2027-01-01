"""NDF2 · three words from a fingerprint, the same on two screens.

When Blender knocks at an EMStudio (EMStudio PT191, EM Tools EMT-BUSSA) both
screens show three words, «tufo · arco · ponte»: if they match, the person
knows what she is attaching to. The protocol that makes the fingerprint
belongs to PT191; here is only the pure part, shared by both tools, with the
test vectors (``data/knock_words_vectors.json``) each of them checks.

**The rule** (version 1):

1. ``h = SHA-256(b"EM-knock-words-v1\\x00" + fingerprint)``;
2. the first 33 bits of ``h`` are three indices of 11 bits each, in order;
3. each index picks a word from the list of the language
   (``data/knock_words.json``: 2048 words in Italian and 2048 in English;
   the same index names the same thing in both, «tufo» and «tuff»);
4. bytes 8 to 11 of ``h``, as an unsigned big-endian integer, modulo
   1 000 000, are the **check number**, written as two groups of three digits
   («047 312»). It does not depend on the language.

Two screens in the same language compare the words. Two screens in
different languages compare the check number (as Bluetooth does with its six
digits), and the words help: index for index they are translations.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union

#: the version of the rule; another rule would have another domain string
VERSION = 1
DOMAIN = b"EM-knock-words-v1\x00"
LANGS = ("it", "en")
#: how many words each list has (11 bits)
WORDS = 2048
#: the separator the screens use between the words
SEPARATOR = " \u00b7 "

_DATA = Path(__file__).resolve().parent.parent / "data"
WORDS_FILE = _DATA / "knock_words.json"
VECTORS_FILE = _DATA / "knock_words_vectors.json"

Fingerprint = Union[bytes, bytearray, memoryview]


@lru_cache(maxsize=1)
def _lists() -> Dict[str, List[str]]:
    doc = json.loads(WORDS_FILE.read_text(encoding="utf-8"))
    out = {lang: list(doc[lang]) for lang in LANGS}
    for lang, words in out.items():
        if len(words) != WORDS:
            raise ValueError(f"knock_words.json: {lang} has {len(words)} words, not {WORDS}")
    return out


def word_list(lang: str) -> List[str]:
    """The 2048 words of ``lang`` (``it`` or ``en``), in index order."""
    if lang not in LANGS:
        raise ValueError(f"no word list for {lang!r} (have: {', '.join(LANGS)})")
    return list(_lists()[lang])


def _digest(fingerprint: Fingerprint) -> bytes:
    if isinstance(fingerprint, str):
        raise TypeError("the fingerprint is bytes: pass bytes.fromhex(...) for a hex string")
    raw = bytes(fingerprint)
    if not raw:
        raise ValueError("an empty fingerprint")
    return hashlib.sha256(DOMAIN + raw).digest()


def indices(fingerprint: Fingerprint) -> Tuple[int, int, int]:
    """The three word indices (0–2047) of ``fingerprint``."""
    top = int.from_bytes(_digest(fingerprint)[:5], "big") >> 7      # the first 33 bits
    return (top >> 22) & 0x7FF, (top >> 11) & 0x7FF, top & 0x7FF


def check_number(fingerprint: Fingerprint) -> str:
    """The six-digit check number, «ddd ddd»: the same in every language."""
    n = int.from_bytes(_digest(fingerprint)[8:12], "big") % 1_000_000
    s = f"{n:06d}"
    return f"{s[:3]} {s[3:]}"


def three_words(fingerprint: Fingerprint, lang: str = "it") -> Dict[str, Any]:
    """→ ``{lang, indices, words, text, check}``: what a screen shows.
    ``text`` is the words joined with « · »."""
    idx = indices(fingerprint)
    words = [word_list(lang)[i] for i in idx]
    return {"lang": lang, "indices": list(idx), "words": words,
            "text": SEPARATOR.join(words), "check": check_number(fingerprint)}


def vectors() -> List[Dict[str, Any]]:
    """The test vectors EMStudio and EM Tools check against."""
    return json.loads(VECTORS_FILE.read_text(encoding="utf-8"))["vectors"]
