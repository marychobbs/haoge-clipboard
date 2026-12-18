"""UUID 生成器核心自测（无 Qt 依赖，离线运行）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pastemate.generators import uuid_gen as g


def main() -> int:
    fails = 0

    # 1. 各版本生成
    for v in g.VERSIONS:
        name = "example.com" if v in ("v3", "v5") else ""
        items = g.generate(v, count=3, name=name)
        assert len(items) == 3, f"{v} 数量不对"
        print(f"{v}: {items[0]}")

    # v3/v5 同名同码
    a = g.generate("v5", name="hello")[0]
    b = g.generate("v5", name="hello")[0]
    assert a == b, "v5 同名应同码"
    c = g.generate("v5", name="world")[0]
    assert a != c, "不同名应不同码"

    # 2. 格式化
    u = g.generate("v4")[0]
    plain = g.format_uuid(u)
    assert len(plain) == 36 and plain.count("-") == 4
    nodash = g.format_uuid(u, dashes=False)
    assert "-" not in nodash and len(nodash) == 32
    upper = g.format_uuid(u, case="upper")
    assert upper == upper.upper()
    braces = g.format_uuid(u, wrap="braces")
    assert braces.startswith("{") and braces.endswith("}")
    cs = g.format_uuid(u, extra="csharp")
    assert cs.startswith("new Guid(\"") and cs.endswith("\")")
    bt = g.format_uuid(u, extra="bytes")
    assert bt.startswith("new byte[] {") and bt.count("0x") == 16
    hx = g.format_uuid(u, extra="hex")
    assert "-" not in hx and len(hx) == 32
    print("format:", plain, "|", nodash, "|", braces)

    # 3. 解析校验
    info = g.inspect(str(u))
    assert info["valid"], info
    assert info["version"] == "v4"
    info2 = g.inspect("{" + str(u).upper() + "}")
    assert info2["valid"] and info2["wrapped"] == "braces" and info2["case"] == "upper"
    bad = g.inspect("not-a-uuid")
    assert not bad["valid"]

    # v1 反解时间
    u1 = g.generate("v1")[0]
    info1 = g.inspect(str(u1))
    assert info1["version"] == "v1" and info1["time"], info1

    # 4. 格式互转
    src = "3f2504e0-4f89-41d3-9a0c-0305e82c3331"
    to_nodash = g.convert(src, case="lower", dashes=False, wrap="none")
    assert to_nodash == "3f2504e04f8941d39a0c0305e82c3331"
    to_upper = g.convert(src, case="upper", dashes=True, wrap="braces")
    assert to_upper == "{3F2504E0-4F89-41D3-9A0C-0305E82C3331}"

    print("\nUUID 自测通过 ✔")
    return fails


if __name__ == "__main__":
    sys.exit(main())
