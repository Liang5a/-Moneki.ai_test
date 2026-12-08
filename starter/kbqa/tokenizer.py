"""分词。"""

from __future__ import annotations

import re
import unicodedata

import jieba

#: 分词规则变了，索引缓存必须失效。
TOKENIZER_VERSION = "tokenizer-3"

#: 中文里几乎不携带信息的字。只用在"查询覆盖率"上，索引照常保留全部词。
STOP_CHARS = frozenset("的了吗呢是在有和与及或就都也还把被给对从向于个些这那哪什么怎样如何多少几请帮我你他它可以能要想会一下少吧啊呀们么样过得着为所")
STOP_WORDS = frozenset("the a an of to in is are and or for on at it this that how what".split())

#: 只把 CJK 连续片段与 ASCII/数字片段送进分词；标点、空白自然成为分隔符。
#: ASCII 片段保留整词，保住 R02/R03/R07/R08/R10/R12/R14 的英文/数字锚点。
_SEGMENT_RE = re.compile(r"[\u3400-\u9fff]+|[a-z0-9]+(?:[-./][a-z0-9]+)*")


def normalise(text: str) -> str:
    """全角转半角、统一大小写，比较与分词都走这一层。"""
    return unicodedata.normalize("NFKC", text or "").lower()


def _is_cjk(segment: str) -> bool:
    return bool(segment) and "\u3400" <= segment[0] <= "\u9fff"


def tokenize(text: str) -> list[str]:
    """中文用 jieba 切词、英文与数字整词保留，直接喂给 BM25。"""
    tokens: list[str] = []
    for segment in _SEGMENT_RE.findall(normalise(text)):
        if _is_cjk(segment):
            tokens.extend(jieba.cut(segment))
        else:
            tokens.append(segment)
    return [token for token in tokens if token]


def content_tokens(text: str) -> list[str]:
    """去掉虚词之后的查询词，用来算"这个问题被文档覆盖了多少"。"""
    kept = []
    for token in tokenize(text):
        if token in STOP_WORDS:
            continue
        if all(char in STOP_CHARS for char in token):
            continue
        kept.append(token)
    return kept
