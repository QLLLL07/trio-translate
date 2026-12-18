"""Local pronunciation hints. Translators still work without the dictionaries."""

from functools import lru_cache
import re
from threading import Lock

_dictionary_lock = Lock()


@lru_cache(maxsize=1)
def japanese_dictionaries():
    import fugashi
    import ipadic
    import pykakasi
    return fugashi.GenericTagger(ipadic.MECAB_ARGS), pykakasi.kakasi()


def spaced(words):
    text = " ".join(words)
    return re.sub(r" +([。！？，、；：,.!?;:])", r"\1", text)


def japanese(text, supplied):
    import jaconv
    tagger, converter = japanese_dictionaries()
    kana, latin = [], []
    for line in text.splitlines():
        written, spoken = [], []
        for word in tagger(line):
            fields = word.feature
            if len(fields) < 9 or fields[0] == "記号":
                written.append(word.surface)
                spoken.append(word.surface)
                continue
            written.append(jaconv.kata2hira(fields[7]))
            if not supplied:
                pronunciation = fields[8]
                if fields[0] == "助詞" and word.surface == "を":
                    pronunciation = "オ"
                roman = "".join(part["hepburn"] for part in converter.convert(pronunciation))
                if "ー" in pronunciation:
                    for vowel, long in zip("aiueo", "āīūēō"):
                        roman = roman.replace(vowel * 2, long)
                # Keep common inflections together, for example yonde imasu.
                if spoken and ((fields[0] == "助動詞" and fields[6] not in ("だ", "です")) or
                               (fields[0] == "助詞" and fields[1] == "接続助詞" and word.surface in ("て", "で"))):
                    spoken[-1] += roman
                else:
                    spoken.append(roman)
        kana.append("".join(written))
        latin.append(spaced(spoken).translate(str.maketrans("。、？！", ".,?!")))
    hiragana = "\n".join(kana)
    romaji = supplied or "\n".join(latin)
    return "\n".join(s for s in [hiragana, romaji] if s and s != text)


def reading(text, code, supplied=""):
    if code == "en":
        return ""
    try:
        if code == "ja":
            # A MeCab tagger cannot serve two worker threads at once.
            with _dictionary_lock:
                return japanese(text, supplied)
        if not supplied and code == "zh-CN":
            from pypinyin import Style, lazy_pinyin
            return "\n".join(spaced(lazy_pinyin(line, style=Style.TONE)) for line in text.splitlines())
    except (ImportError, OSError, RuntimeError, ValueError, IndexError):
        # A missing dictionary should never discard a successful translation.
        pass
    return supplied
