"""查询侧术语扩展：dict 热路径 + 可选在线翻译冷路径 + 成功结果缓存。"""

from __future__ import annotations

import hashlib
import json
import os
import random
import signal
import threading
import urllib.parse
import urllib.request
from collections import OrderedDict
from typing import Optional

from .tokenizer import content_tokens, normalise, tokenize

#: 通用业务术语（热路径，零延迟）。不含题目答案、金额、文档编号。
_TOPIC_TERMS: dict[str, tuple[str, ...]] = {
    "三文鱼": ("salmon",),
    "断供": ("rejected", "shortage", "supply"),
    "供应商": ("supply", "vendor", "supplier"),
    "赔了": ("credit note", "compensation", "reimbursement"),
    "赔偿": ("credit note", "compensation"),
    "退款": ("refund",),
    "发票": ("invoice",),
    "台风": ("typhoon",),
    "闭店": ("closure",),
    "折扣": ("discount",),
}

_TRANSLATE_ENABLED = os.environ.get("QUERY_TRANSLATE_ENABLED", "1") == "1"
_TRANSLATE_TIMEOUT = float(os.environ.get("QUERY_TRANSLATE_TIMEOUT", "2.0"))

_TRANSLATE_CACHE: OrderedDict[str, tuple[str, ...]] = OrderedDict()
_CACHE_LOCK = threading.Lock()
_MAX_CACHE = 256

_translator = None
_translator_lock = threading.Lock()


def _has_cjk(text: str) -> bool:
    return any("\u3400" <= char <= "\u9fff" for char in text)


def _baidu_translate(text: str) -> Optional[str]:
    appid = os.environ.get("BAIDU_APPID")
    secret = os.environ.get("BAIDU_SECRET")
    if not appid or not secret:
        return None
    salt = str(random.randint(32768, 65536))
    sign = hashlib.md5((appid + text + salt + secret).encode()).hexdigest()
    params = urllib.parse.urlencode(
        {"q": text, "from": "zh", "to": "en", "appid": appid, "salt": salt, "sign": sign}
    )
    try:
        with urllib.request.urlopen(
            "https://fanyi-api.baidu.com/api/trans/vip/translate?" + params,
            timeout=_TRANSLATE_TIMEOUT,
        ) as response:
            data = json.loads(response.read().decode("utf-8"))
        return "\n".join(item["dst"] for item in data.get("trans_result", [])) or None
    except Exception:
        return None


def _get_translator():
    """懒加载可选翻译器；没有可用后端时返回 None，不抛异常。"""
    global _translator
    if not _TRANSLATE_ENABLED:
        return None
    if _translator is None:
        with _translator_lock:
            if _translator is None:
                if os.environ.get("BAIDU_APPID") and os.environ.get("BAIDU_SECRET"):
                    _translator = "baidu"
                else:
                    for module_name in ("deep_translator", "libretranslatepy", "translate"):
                        try:
                            __import__(module_name)
                            _translator = module_name
                            break
                        except Exception:
                            continue
                    if _translator is None:
                        _translator = ""
    return _translator or None


def _call_translator(backend: str, text: str) -> Optional[str]:
    if backend == "baidu":
        return _baidu_translate(text)
    if backend == "deep_translator":
        try:
            from deep_translator import GoogleTranslator

            return GoogleTranslator(source="zh-CN", target="en").translate(text)
        except Exception:
            try:
                from deep_translator import MyMemoryTranslator

                return MyMemoryTranslator(source="zh-CN", target="en").translate(text)
            except Exception:
                return None
    if backend == "libretranslatepy":
        try:
            from libretranslatepy import LibreTranslate

            return LibreTranslate().translate(text, source="zh", target="en")
        except Exception:
            return None
    if backend == "translate":
        try:
            from translate import Translator

            return Translator(to_lang="en", from_lang="zh").translate(text)
        except Exception:
            return None
    return None


def _translate_once(text: str) -> Optional[str]:
    """带超时的单次翻译；任何异常/超时都返回 None。"""
    backend = _get_translator()
    if backend is None:
        return None

    def _plain() -> Optional[str]:
        try:
            return _call_translator(backend, text)
        except Exception:
            return None

    if not hasattr(signal, "SIGALRM"):
        return _plain()

    def _on_timeout(signum, frame):
        raise TimeoutError("translation timeout")

    try:
        previous = signal.signal(signal.SIGALRM, _on_timeout)
    except ValueError:
        return _plain()
    signal.setitimer(signal.ITIMER_REAL, _TRANSLATE_TIMEOUT)
    try:
        return _call_translator(backend, text)
    except Exception:
        return None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _translated_terms(query: str) -> tuple[str, ...]:
    """翻译结果 → 去重后的英文内容词；失败不写缓存。"""
    key = query.strip()
    with _CACHE_LOCK:
        if key in _TRANSLATE_CACHE:
            _TRANSLATE_CACHE.move_to_end(key)
            return _TRANSLATE_CACHE[key]

    translated = _translate_once(query)
    if not translated:
        return ()
    terms = tuple(dict.fromkeys(content_tokens(translated)))
    if not terms:
        return ()
    with _CACHE_LOCK:
        _TRANSLATE_CACHE[key] = terms
        if len(_TRANSLATE_CACHE) > _MAX_CACHE:
            _TRANSLATE_CACHE.popitem(last=False)
    return terms


def expanded_terms(query: str) -> tuple[list[str], list[str]]:
    """返回 (dict 锚点, 翻译锚点)，两类分开合并以便使用不同权重。"""
    lowered = normalise(query)
    dict_terms: list[str] = []
    for zh, en_list in _TOPIC_TERMS.items():
        if zh in lowered:
            for en in en_list:
                dict_terms.extend(tokenize(en))
    dict_terms = [t for t in dict.fromkeys(dict_terms) if t]

    trans_terms: list[str] = []
    if _TRANSLATE_ENABLED and _has_cjk(lowered):
        trans_terms = [t for t in _translated_terms(query) if t not in set(dict_terms)]
    return dict_terms, trans_terms
