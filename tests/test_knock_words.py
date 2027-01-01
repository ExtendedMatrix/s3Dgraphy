"""NDF2 · the three words of the knock: the rule, the vectors, the two lists."""
import hashlib
import json
import re

import pytest

from s3dgraphy.tools import knock_words as K

DOC = json.loads(K.WORDS_FILE.read_text(encoding="utf-8"))
IT, EN = DOC["it"], DOC["en"]


def test_the_vectors_are_the_rule():
    """Each vector recomputed here, by the written rule, without the module."""
    vecs = K.vectors()
    assert len(vecs) >= 8
    for v in vecs:
        fp = bytes.fromhex(v["fingerprint_hex"])
        h = hashlib.sha256(b"EM-knock-words-v1\x00" + fp).digest()
        assert h.hex() == v["digest_hex"]
        bits = "".join(f"{b:08b}" for b in h)
        idx = [int(bits[i:i + 11], 2) for i in (0, 11, 22)]
        assert idx == v["indices"]
        assert [IT[i] for i in idx] == v["it"] and [EN[i] for i in idx] == v["en"]
        n = f"{int.from_bytes(h[8:12], 'big') % 1_000_000:06d}"
        assert f"{n[:3]} {n[3:]}" == v["check"]


def test_the_module_gives_the_vectors_in_both_languages():
    for v in K.vectors():
        fp = bytes.fromhex(v["fingerprint_hex"])
        it, en = K.three_words(fp, "it"), K.three_words(fp, "en")
        assert it["words"] == v["it"] and en["words"] == v["en"]
        assert it["indices"] == en["indices"] == v["indices"]
        assert it["check"] == en["check"] == v["check"]
        assert it["text"] == " · ".join(v["it"])


def test_one_vector_written_out():
    """The one to copy into EMStudio and EM Tools first."""
    got = K.three_words(bytes(32), "it")
    assert got == {"lang": "it", "indices": got["indices"], "words": ["forra", "cremisi", "lento"],
                   "text": "forra · cremisi · lento", "check": "265 036"}
    assert K.three_words(bytes(32), "en")["words"] == ["ravine", "scarlet", "slow"]


def test_bytes_only_and_never_empty():
    with pytest.raises(TypeError):
        K.three_words("00" * 32)
    with pytest.raises(ValueError):
        K.three_words(b"")
    with pytest.raises(ValueError):
        K.three_words(b"\x00", "fr")
    assert K.three_words(bytearray(32)) == K.three_words(bytes(32))
    assert K.three_words(memoryview(bytes(32))) == K.three_words(bytes(32))


def test_check_number_shape_and_spread():
    seen_idx, seen_check = set(), set()
    for i in range(2000):
        fp = hashlib.sha256(i.to_bytes(4, "big")).digest()
        idx, check = K.indices(fp), K.check_number(fp)
        assert all(0 <= x < 2048 for x in idx)
        assert re.fullmatch(r"\d{3} \d{3}", check)
        seen_idx.update(idx)
        seen_check.add(check)
    assert len(seen_idx) > 1700          # 6000 draws from 2048: most words come out
    assert len(seen_check) > 1990        # a million numbers: collisions are rare


# ------------------------------------------------------------------ the lists
def test_two_lists_of_2048_short_words():
    assert len(IT) == len(EN) == K.WORDS == 2048
    for words in (IT, EN):
        assert len(set(words)) == 2048
        for w in words:
            assert re.fullmatch(r"[a-z]{3,8}", w), w


def test_a_word_in_both_lists_stands_at_the_same_index():
    """Two screens in two languages never show one word for two things."""
    where_en = {w: i for i, w in enumerate(EN)}
    for i, w in enumerate(IT):
        if w in where_en:
            assert where_en[w] == i, w


def _key_it(w):
    w = re.sub(r"ch", "k", w)
    w = re.sub(r"gh", "g", w)
    w = re.sub(r"c(?=[ei])", "C", w)
    w = w.replace("c", "k").replace("q", "k").replace("h", "")
    w = w.translate(str.maketrans("bdgvzm", "ptkfsn"))
    return re.sub(r"(.)\1+", r"\1", w)


def _key_en(w):
    for a, b in [("tch", "ch"), ("ph", "f"), ("ck", "k"), ("wh", "w"), ("wr", "r"), ("kn", "n"),
                 ("gh", ""), ("ee", "i"), ("ea", "i"), ("ie", "i"), ("ai", "a"), ("ay", "a"),
                 ("ei", "a"), ("oa", "o"), ("ow", "o"), ("ou", "o")]:
        w = w.replace(a, b)
    w = re.sub(r"c(?=[eiy])", "s", w)
    w = w.replace("c", "k").replace("q", "k").replace("x", "ks").replace("y", "i")
    w = w.translate(str.maketrans("bdgvz", "ptkfs"))
    return re.sub(r"(.)\1+", r"\1", w)


def test_distinct_by_ear():
    """No two words of a list share a rough sound key: voiced and voiceless
    consonants count as one (b/p, d/t, g/k, v/f, z/s; in Italian also m/n),
    double letters as single ones, and the spellings of one English sound as
    one; two Italian words never differ only by the last vowel (tufo/tufa)."""
    for words, key in ((IT, _key_it), (EN, _key_en)):
        keys = {}
        for w in words:
            k = key(w)
            assert k not in keys, (w, keys.get(k))
            keys[k] = w
    stems = {}
    for w in IT:
        s = w[:-1] if w[-1] in "aeiou" else w
        assert s not in stems, (w, stems.get(s))
        stems[s] = w


#: words that must never come out (crude, rude, sad, or a number in disguise)
UNWANTED_IT = set("""cazzo fica figa palle palla minchia fesso frocio zoccola passera uccello
gnocca topa pisello fava sega scopa pompa corna canna droga morte tomba bara sangue arma
spada fucile bomba guerra malato febbre vino birra maiale porco vacca troia cagna asino
capra civetta balena pollo verme iena rospo cozza vongola finocchio lucciola scimmia
salame uno due tre quattro cinque sei sette otto nove dieci codice numero cifra""".split())
UNWANTED_EN = set("""ass cock bitch pussy bust nuts balls screw jerk prick tit shag knob dick
fag bum beaver pot grass crack coke speed queen fairy pansy gay dyke bush muff rubber bone
bang hump pump booty tail death grave coffin blood gun bomb war sick drug wine beer monkey
one two three four five six seven eight nine ten code number digit""".split())


def test_no_unwanted_words():
    assert not set(IT) & UNWANTED_IT
    assert not set(EN) & UNWANTED_EN
