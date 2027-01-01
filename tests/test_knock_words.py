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


# ------------------------------------------------------------- homophones (NDF3)
#: English homophones and near-homophones: the rough sound key does not see
#: them (thyme/time, flour/flower, plumb/plum, carat/carrot…). Groups split by
#: «|»; at most one word of a group may stand in the list. «gouge» is near both
#: «gauge» and «gorge», which stay apart from each other.
HOMOPHONES_EN = """
thyme time | flour flower | hare hair | plane plain | chord cord | fur fir | sew sow so |
plumb plum | sauce source | carat carrot caret karat | gouge gauge | gouge gorge |
currant current | gnu new knew | hangar hanger |
pear pair pare | beach beech | quay key | root route | bear bare | deer dear | hole whole |
knight night | knot not | know no | meat meet | peace piece | sail sale | sea see |
son sun | tail tale | weak week | wood would wooed | bee be | berry bury | blew blue |
board bored | bread bred | brake break | buy by bye | cell sell | cent scent sent |
cereal serial | cheap cheep | chili chilly | coarse course | colonel kernel | creak creek |
dew due | die dye | doe dough | ewe you yew | fair fare | feat feet | flea flee |
flew flu flue | for four fore | foul fowl | gait gate | grate great | groan grown |
guessed guest | hall haul | heal heel | hear here | heard herd | higher hire |
hoarse horse | hour our | idle idol | in inn | isle aisle | lain lane | lead led |
leak leek | lessen lesson | loan lone | made maid | mail male | main mane | maize maze |
medal meddle | mind mined | moose mousse | morning mourning | muscle mussel | naval navel |
none nun | oar or ore | one won | paced paste | pail pale | pain pane | passed past |
pause paws pores | peak peek pique | peal peel | pedal peddle | plaice place | pole poll |
pour pore poor | pray prey | principal principle | rain reign rein | raise rays raze |
rap wrap | read reed | real reel | right write rite | ring wring | road rode rowed |
role roll | rose rows | rung wrung | rye wry | scene seen | seam seem | shoe shoo |
sighed side | sight site cite | sole soul | some sum | stair stare | stake steak |
steal steel | suite sweet | tacks tax | tea tee | team teem | tide tied | toe tow |
vain vane vein | wade weighed | wait weight | waist waste | ware wear where |
way weigh whey | weather whether | which witch | wine whine | yoke yolk | bale bail |
ball bawl | band banned | baron barren | base bass | beat beet | bolder boulder |
bough bow beau | bridal bridle | burrow borough | cannon canon | ceiling sealing |
cellar seller | cheque check | choral coral | clause claws | cymbal symbol |
draft draught | faint feint | flare flair | frees freeze frieze | gilt guilt |
grill grille | hay hey | hew hue | holy wholly | knead need kneed | knows nose |
lynx links | manner manor | mare mayor | marshal martial | mewl mule | mist missed |
mode mowed | mote moat | nay neigh | pearl purl | pie pi | plait plate | pros prose |
rack wrack | rest wrest | roe row | rote wrote | rude rued | sane seine | scull skull |
sees seas seize | serf surf | sheer shear | sighs size | slay sleigh | soar sore |
sword soared | tern turn | there their | throne thrown | through threw | tier tear tare |
toad towed toed | told tolled | vial vile | wail whale | war wore | warn worn |
we wee | wet whet | ale ail | altar alter | ant aunt | arc ark | ate eight |
aural oral | bald bawled | bard barred | bark barque | bean been | birth berth |
boar bore | brews bruise | brows browse | bussed bust | carol carrel | caught court |
chews choose | clime climb | close clothes | cue queue | dam damn | days daze |
dense dents | desert dessert | discreet discrete | done dun | dual duel | earn urn |
eye aye | fairy ferry | faun fawn | find fined | flex flecks | flocks phlox |
floe flow | forth fourth | gamble gambol | genes jeans | gnaw nor | gorilla guerrilla |
grays graze | hart heart | heir air | him hymn | hoard horde | hoes hose |
jewel joule | knit nit | lacks lax | laps lapse | lea lee | lie lye | liar lyre |
locks lochs lox | loot lute | mall maul | marten martin | mask masque | meter metre |
might mite | mince mints | moan mown | morn mourn | nave knave | oh owe |
palate palette pallet | peer pier | pleas please | pride pried | profit prophet |
reek wreak | rheum room | rime rhyme | rot wrought | rough ruff | rout route |
sac sack | sensor censor | serge surge | sic sick | sign sine | slew slough |
sold soled | stalk stork | straight strait | taught taut | teas tease | tense tents |
tic tick | timber timbre | tracked tract | troop troupe | vary very | wax whacks |
wheel weal | whirled world | whined wind | yore your | knap nap | knob nob |
merry marry | moor more | raiser razor | ruse rues | shore sure | stile style |
throe throw | capital capitol | council counsel | dyeing dying | ewes use |
gored gourd | lichen liken | mantel mantle | minor miner | pistil pistol |
racket racquet | sear seer sere | sleight slight | wain wane | tuba tuber
"""

#: Italian is written as it sounds: besides the sound key, the silent «h»
#: (anno/hanno) and the «i» that is not heard after c, g, sc before «e»
#: (cieco/ceco, camicie/camice).
HOMOPHONES_IT = """
anno hanno | ai hai | cielo celo | cieco ceco | camicie camice | valigie valige |
ciliegie ciliege | province provincie | scienza scenza | coscienza coscenza
"""


#: three pairs the table finds that were not among the 23 of the handoff
_NOT_IN_THE_23 = {("currant", "current"), ("gnu", "new"), ("hangar", "hanger")}


def _groups(text):
    return [set(g.split()) for g in text.split("|") if g.split()]


def _homophones_in(words, table):
    have = set(words)
    return sorted(tuple(sorted(g & have)) for g in _groups(table) if len(g & have) > 1)


def _key_it_heard(w):
    """The Italian sound key, with the letters that are not heard taken out."""
    w = re.sub(r"^h", "", w)
    w = re.sub(r"(?<=[cg])i(?=e)", "", w)
    return _key_it(w.replace("qu", "cu"))


def test_no_homophones():
    """No two words of a list sound the same (NDF3: thyme/time, flour/flower,
    hare/hair, plane/plain, chord/cord, fur/fir, sew/sow, plumb/plum,
    sauce/source, carat/carrot, gouge/gauge/gorge slipped past the sound key)."""
    found = [pair for pair in _homophones_in(EN, HOMOPHONES_EN) if pair not in _NOT_IN_THE_23]
    assert found == []
    assert _homophones_in(IT, HOMOPHONES_IT) == []
    keys = {}
    for w in IT:
        k = _key_it_heard(w)
        assert k not in keys, (w, keys.get(k))
        keys[k] = w


def test_the_homophone_check_sees_what_the_sound_key_missed():
    """The check fails on the eleven pairs the lists of NDF2 had."""
    old = ["thyme", "time", "flour", "flower", "hare", "hair", "plane", "plain", "chord",
           "cord", "fur", "fir", "sew", "sow", "plumb", "plum", "sauce", "source",
           "carat", "carrot", "gouge", "gauge", "gorge"]
    found = _homophones_in(old, HOMOPHONES_EN)
    assert len(found) == 12 and {w for pair in found for w in pair} == set(old)
    assert ("gauge", "gouge") in found and ("gorge", "gouge") in found
    # the rough key alone saw none of them
    assert all(len({_key_en(w) for w in pair}) == len(pair) for pair in found)
    assert _homophones_in(["cieco", "ceco", "anno", "hanno"], HOMOPHONES_IT) == [
        ("anno", "hanno"), ("ceco", "cieco")]
    assert _key_it_heard("camicie") == _key_it_heard("camice")
