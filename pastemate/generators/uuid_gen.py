"""UUID 生成、格式化、解析校验与格式互转。

纯标准库（uuid / secrets / datetime），不依赖 Qt，方便单独自测。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

# RFC 4122 时间戳起点：1582-10-15 00:00:00 UTC
_UUID_EPOCH = datetime(1582, 10, 15, tzinfo=timezone.utc)

# 命名空间（RFC 4122 预定义）
NAMESPACES = {
    "dns": uuid.NAMESPACE_DNS,
    "url": uuid.NAMESPACE_URL,
    "oid": uuid.NAMESPACE_OID,
    "x500": uuid.NAMESPACE_X500,
}

# 支持的版本
VERSIONS = ("v4", "v1", "v3", "v5")

# 包裹方式
WRAPS = ("none", "braces", "parens")


def generate(
    version: str = "v4",
    count: int = 1,
    namespace: str = "dns",
    name: str = "",
) -> list[uuid.UUID]:
    """生成 count 个 UUID。

    version: v4 / v1 / v3 / v5
    namespace: v3/v5 的命名空间 key（dns/url/oid/x500）
    name: v3/v5 的名称
    """
    count = max(1, min(int(count), 100))
    ns = NAMESPACES.get(namespace, uuid.NAMESPACE_DNS)
    out: list[uuid.UUID] = []
    for _ in range(count):
        if version == "v1":
            out.append(uuid.uuid1())
        elif version == "v3":
            out.append(uuid.uuid3(ns, name or ""))
        elif version == "v5":
            out.append(uuid.uuid5(ns, name or ""))
        else:
            out.append(uuid.uuid4())
    return out


def format_uuid(
    u: uuid.UUID,
    case: str = "lower",
    dashes: bool = True,
    wrap: str = "none",
    extra: str = "plain",
) -> str:
    """按选项格式化一个 UUID。

    case: lower / upper
    dashes: True 带横线，False 去横线
    wrap: none / braces / parens
    extra: plain / csharp / bytes / hex
    """
    if dashes:
        body = str(u)
    else:
        body = u.hex

    if case == "upper":
        body = body.upper()

    if wrap == "braces":
        body = "{" + body + "}"
    elif wrap == "parens":
        body = "(" + body + ")"

    if extra == "csharp":
        # new Guid("...")；C# 写法内部用标准带横线小写即可
        inner = "{" + str(u) + "}" if wrap == "none" else body
        return f'new Guid("{inner}")'
    if extra == "bytes":
        # 字节数组：new byte[] { 0x.., ... }
        return "new byte[] { " + ", ".join(f"0x{b:02X}" for b in u.bytes) + " }"
    if extra == "hex":
        return u.hex.upper() if case == "upper" else u.hex
    return body


def parse(text: str) -> Optional[uuid.UUID]:
    """尝试解析一个 UUID 字符串，失败返回 None。容忍横线/大小写/包裹。"""
    s = (text or "").strip()
    if not s:
        return None
    # 去掉包裹和常见空白
    s = s.strip("{}()<> \t\r\n")
    try:
        return uuid.UUID(s)
    except (ValueError, AttributeError, TypeError):
        return None


def inspect(text: str) -> dict:
    """解析校验：返回判定信息。

    返回 dict: valid / version / variant / case / dashes / wrapped / time(v1)
    """
    result: dict = {
        "valid": False,
        "version": None,
        "variant": None,
        "case": None,
        "dashes": None,
        "wrapped": "none",
        "time": None,
        "error": None,
    }
    u = parse(text)
    if u is None:
        result["error"] = "不是合法的 UUID"
        return result

    result["valid"] = True
    result["version"] = f"v{u.version}" if u.version else "未知"
    result["variant"] = str(u.variant)

    raw = (text or "").strip()
    if raw.startswith("{") and raw.endswith("}"):
        result["wrapped"] = "braces"
    elif raw.startswith("(") and raw.endswith(")"):
        result["wrapped"] = "parens"

    inner = raw.strip("{}()<> \t\r\n")
    result["dashes"] = "-" in inner
    result["case"] = "upper" if any(ch.isalpha() and ch.isupper() for ch in inner) else "lower"

    if u.version == 1:
        try:
            # .time 是自 1582-10-15 起的 100 纳秒计数
            dt = _UUID_EPOCH + timedelta(microseconds=u.time // 10)
            result["time"] = dt.strftime("%Y-%m-%d %H:%M:%S") + " UTC"
        except Exception:
            result["time"] = None
    return result


def convert(text: str, case: str, dashes: bool, wrap: str, extra: str = "plain") -> Optional[str]:
    """格式互转：把已有 UUID 切到目标格式。"""
    u = parse(text)
    if u is None:
        return None
    return format_uuid(u, case=case, dashes=dashes, wrap=wrap, extra=extra)
