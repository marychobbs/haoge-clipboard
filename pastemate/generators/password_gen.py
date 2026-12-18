"""密码 / PIN / 可读密码生成与强度评估。

纯标准库，随机源用 secrets（密码学安全随机），不依赖 Qt。
"""
from __future__ import annotations

import secrets
import string
from dataclasses import dataclass

LOWER = string.ascii_lowercase
UPPER = string.ascii_uppercase
DIGITS = string.digits
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.<>?/~"
# 易混字符：视觉上容易看错的字符
SIMILAR = "0O1lI|`'"


@dataclass
class PasswordOptions:
    length: int = 16
    upper: bool = True
    lower: bool = True
    digits: bool = True
    symbols: bool = True
    exclude_similar: bool = False
    need_digit: bool = False
    need_symbol: bool = False
    count: int = 1


def _pool(opts: PasswordOptions) -> str:
    pool = ""
    if opts.lower:
        pool += LOWER
    if opts.upper:
        pool += UPPER
    if opts.digits:
        pool += DIGITS
    if opts.symbols:
        pool += SYMBOLS
    if opts.exclude_similar:
        pool = "".join(ch for ch in pool if ch not in SIMILAR)
    return pool


def _categories(opts: PasswordOptions) -> list[str]:
    cats: list[str] = []
    lower = LOWER
    upper = UPPER
    digits = DIGITS
    symbols = SYMBOLS
    if opts.exclude_similar:
        lower = "".join(c for c in lower if c not in SIMILAR)
        upper = "".join(c for c in upper if c not in SIMILAR)
        digits = "".join(c for c in digits if c not in SIMILAR)
        symbols = "".join(c for c in symbols if c not in SIMILAR)
    if opts.lower:
        cats.append(lower)
    if opts.upper:
        cats.append(upper)
    if opts.digits:
        cats.append(digits)
    if opts.symbols:
        cats.append(symbols)
    if opts.exclude_similar:
        cats = ["".join(c for c in cat if c not in SIMILAR) for cat in cats]
    return [c for c in cats if c]


def _one(pool: str) -> str:
    return secrets.choice(pool)


def generate_one(opts: PasswordOptions) -> str:
    """按选项生成一个密码；满足必含规则，不满足自动重抽。"""
    length = max(4, min(int(opts.length), 64))
    pool = _pool(opts)
    if not pool:
        # 兜底：至少小写字母
        pool = LOWER
        opts.lower = True

    cats = _categories(opts)
    must: list[str] = []
    if opts.need_digit and opts.digits:
        must.append(DIGITS if not opts.exclude_similar else "".join(c for c in DIGITS if c not in SIMILAR))
    if opts.need_symbol and opts.symbols:
        must.append(SYMBOLS if not opts.exclude_similar else "".join(c for c in SYMBOLS if c not in SIMILAR))

    for _ in range(50):
        chars = [_one(pool) for _ in range(length)]
        # 先保证必含类别各放一个
        insert_at = 0
        for cat in must:
            if cat:
                chars[insert_at] = _one(cat)
                insert_at += 1
        # 至少覆盖勾选到的类别之一分布（不强求全覆盖，避免过长受限）
        secrets.SystemRandom().shuffle(chars)
        pwd = "".join(chars)
        if _satisfies(pwd, opts):
            return pwd
    # 兜底：直接拼
    return "".join(_one(pool) for _ in range(length))


def _satisfies(pwd: str, opts: PasswordOptions) -> bool:
    if opts.need_digit and opts.digits and not any(c in DIGITS for c in pwd):
        return False
    if opts.need_symbol and opts.symbols and not any(c in SYMBOLS for c in pwd):
        return False
    return True


def generate(opts: PasswordOptions) -> list[str]:
    """批量生成，数量 1–20。"""
    n = max(1, min(int(opts.count), 20))
    return [generate_one(opts) for _ in range(n)]


def generate_pin(length: int = 4) -> str:
    """纯数字 PIN 码，4–8 位。"""
    length = max(4, min(int(length), 8))
    return "".join(secrets.choice(DIGITS) for _ in range(length))


def generate_readable(length: int = 12) -> str:
    """可读密码：去掉易混字符，只用字母数字，好念好报。"""
    length = max(6, min(int(length), 32))
    pool = (LOWER + UPPER + DIGITS)
    pool = "".join(c for c in pool if c not in SIMILAR)
    return "".join(secrets.choice(pool) for _ in range(length))


def strength(pwd: str) -> dict:
    """强度评估：返回 score(0-4) 与档位标签。

    档位：弱 / 中 / 强 / 极强。
    """
    if not pwd:
        return {"score": 0, "label": "弱"}
    n = len(pwd)
    kinds = 0
    if any(c in LOWER for c in pwd):
        kinds += 1
    if any(c in UPPER for c in pwd):
        kinds += 1
    if any(c in DIGITS for c in pwd):
        kinds += 1
    if any(c in SYMBOLS for c in pwd):
        kinds += 1

    # 熵粗估：长度 × 字符集档位
    pool_size = 26 * kinds + (10 if any(c in DIGITS for c in pwd) else 0)
    import math

    entropy = n * math.log2(max(pool_size, 2))

    if entropy < 40 or n < 8:
        score = 0
    elif entropy < 60:
        score = 1
    elif entropy < 80:
        score = 2
    else:
        score = 3
    # 字符集过单一降一档
    if kinds == 1 and score > 0:
        score -= 1

    labels = ["弱", "中", "强", "极强"]
    return {"score": score, "label": labels[score], "entropy": round(entropy, 1)}
