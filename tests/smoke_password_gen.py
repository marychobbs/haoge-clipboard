"""密码生成器核心自测（无 Qt 依赖，离线运行）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pastemate.generators import password_gen as pg


def main() -> int:
    # 默认生成
    opts = pg.PasswordOptions()
    pwd = pg.generate_one(opts)
    assert len(pwd) == 16, pwd
    print("默认:", pwd, pg.strength(pwd))

    # 批量
    batch = pg.generate(pg.PasswordOptions(count=5))
    assert len(batch) == 5
    assert len(set(batch)) == 5, "批量不应重复"

    # 必含数字 + 符号
    opts2 = pg.PasswordOptions(length=12, need_digit=True, need_symbol=True)
    p2 = pg.generate_one(opts2)
    assert any(c.isdigit() for c in p2), p2
    assert any(c in pg.SYMBOLS for c in p2), p2
    print("必含:", p2, pg.strength(p2))

    # 排除易混字符
    opts3 = pg.PasswordOptions(length=16, exclude_similar=True)
    p3 = pg.generate_one(opts3)
    assert not any(c in pg.SIMILAR for c in p3), p3

    # PIN
    pin = pg.generate_pin(6)
    assert len(pin) == 6 and pin.isdigit(), pin
    print("PIN:", pin)

    # 可读密码
    rd = pg.generate_readable(12)
    assert len(rd) == 12 and not any(c in pg.SIMILAR for c in rd), rd
    print("可读:", rd)

    # 强度档位
    assert pg.strength("123456")["label"] == "弱"
    strong = pg.generate_one(pg.PasswordOptions(length=20, symbols=True))
    print("强度示例:", strong, pg.strength(strong))

    print("\n密码自测通过 ✔")
    return 0


if __name__ == "__main__":
    sys.exit(main())
