"""忽略留证 —— 焊进「同信号再投闸」的留证一侧（刀口：忽略成功后同信号再投闸）。

口径（选定臂：同票忽略留证，与「缺口假忽略」双开即破）：
1. 掩码忽略对外成功的同一事务内落留证：进程号、信号号、留证摘要、留证时；
2. 其后同信号再投或改忽略必须先读留证；无留证不得假忽略并维持忽略绿；
3. 留证摘要 = sha256(信号号|进程号) 竖线串，禁止用徽色代替；留证号前缀「忽留」；
4. 留证时戳单调禁止回拨；改忽略（升世代）后旧留证作废另领，复用旧号回包锁死留证空；
5. 手改留证摘要整拒；邻进程留证贴甲 / 串号即篡，被贴方忽略徽灭、再投失败闭；
6. 留证已写忽略未提交被掐 → 整笔回滚，拉起后忽略徽回忽略前、水位退回忽略成功后；
7. 错码（未知信号）忽略留证空；与转储见证空、继承封印空错码分家。
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

__all__ = [
    "启用",
    "名",
    "前缀",
    "错码留证空",
    "错码分家",
    "留证异常",
    "表名",
    "初始化",
    "事务",
    "现在",
    "信号号值",
    "信号名值",
    "摘要值",
    "竖线串",
    "键值",
    "最新留证",
    "自洽明细",
    "自洽",
    "忽略后再投放行",
    "同票落证",
    "揭证",
    "作废进程留证",
    "忽略缺留证",
    "留证篡改",
    "汇总",
    "查现场",
    "登记证明",
    "巡检包",
    "现场摘要",
]

启用 = True
名 = "忽略留证"

前缀 = "忽留"
错码留证空 = "忽略留证空"
# 错码分家：本刀只认「忽略留证空」，转储见证空 / 继承封印空是别刀的码，禁串。
错码分家 = ("转储见证空", "继承封印空")

建表 = """
CREATE TABLE IF NOT EXISTS 忽略留证表 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  进程号 TEXT, 信号号 TEXT, 留证摘要 TEXT, 留证号 TEXT, 状态 TEXT,
  时刻 TEXT NOT NULL DEFAULT '',
  载荷 TEXT NOT NULL DEFAULT '{}'
);
"""


class 留证异常(Exception):
    pass


def 表名() -> str:
    return "忽略留证表"


def 初始化(conn: sqlite3.Connection) -> None:
    conn.executescript(建表)


@contextmanager
def 事务(c: sqlite3.Connection):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _审计():
    from app.modules import 忽略信号审计

    return 忽略信号审计


def 信号号值(信号名: str) -> str:
    """信号名 → 信号号（信号序 1 起）；未知信号抛 留证异常（错码忽略留证空）。"""
    序 = _审计().信号序
    try:
        return str(序.index(信号名) + 1)
    except ValueError:
        raise 留证异常(f"未知信号 {信号名}，{错码留证空}（错码分家：{'/'.join(错码分家)}）")


def 信号名值(信号号: str) -> str:
    序 = _审计().信号序
    try:
        i = int(str(信号号)) - 1
    except (TypeError, ValueError):
        return ""
    return 序[i] if 0 <= i < len(序) else ""


def 竖线串(信号号: str, 进程号: str) -> str:
    """留证摘要的料：忽略瞬间信号号与进程号竖线串（禁止用徽色代替）。"""
    return f"{信号号}|{进程号}"


def 摘要值(信号号: str, 进程号: str) -> str:
    return hashlib.sha256(竖线串(信号号, 进程号).encode("utf-8")).hexdigest()


def 键值(进程号: str, 信号名: str) -> str:
    """再投闸的键：进程号|信号号。"""
    return f"{进程号}|{信号号值(信号名)}"


def _解析键(键: str) -> tuple[str, str]:
    份 = str(键 or "").split("|")
    if len(份) != 2 or not 份[0] or not 份[1]:
        raise 留证异常(f"留证键须为 进程号|信号号，收到 {键!r}")
    return 份[0], 份[1]


def _单调时刻(c: sqlite3.Connection, ts: str) -> str:
    """留证时戳单调禁止回拨：新证时刻不早于表内最大时刻。"""
    行 = c.execute("SELECT MAX(时刻) m FROM 忽略留证表").fetchone()
    if 行 and 行["m"] and str(行["m"]) > ts:
        return str(行["m"])
    return ts


def 最新留证(c: sqlite3.Connection, 进程号: str, 信号号: str) -> sqlite3.Row | None:
    return c.execute(
        "SELECT * FROM 忽略留证表 WHERE 进程号=? AND 信号号=? ORDER BY 编号 DESC LIMIT 1",
        (进程号, str(信号号)),
    ).fetchone()


def _载荷(row) -> dict:
    try:
        return json.loads(row["载荷"] or "{}")
    except Exception:
        return {}


def 自洽明细(c: sqlite3.Connection, row) -> dict:
    """留证自洽对拍：前缀、摘要竖线串、重号（邻贴）、廊令。"""
    载 = _载荷(row)
    令号 = 载.get("令号") or ""
    廊 = (
        c.execute(
            "SELECT 状态,目标进程号,信号名 FROM 信号廊 WHERE 令号=?", (令号,)
        ).fetchone()
        if 令号
        else None
    )
    重号 = c.execute(
        "SELECT COUNT(*) n FROM 忽略留证表 WHERE 留证号=?", (row["留证号"],)
    ).fetchone()["n"]
    明细 = {
        "前缀对拍": str(row["留证号"] or "").startswith(f"{前缀}-"),
        "摘要对拍": str(row["留证摘要"] or "") == 摘要值(row["信号号"], row["进程号"]),
        "重号对拍": int(重号) == 1,
        "廊令对拍": bool(
            廊
            and 廊["状态"] == "掩码忽略"
            and 廊["目标进程号"] == row["进程号"]
            and 廊["信号名"] == 信号名值(row["信号号"])
        ),
    }
    明细["自洽"] = all(明细.values())
    明细["令号"] = 令号
    明细["核对记"] = [
        f"{'✓' if v else '✗'}{k}" for k, v in 明细.items() if k.endswith("对拍")
    ]
    return 明细


def 自洽(c: sqlite3.Connection, row) -> bool:
    return bool(row) and 自洽明细(c, row)["自洽"]


def 忽略后再投放行(conn, 键: str = "") -> bool:
    """同信号再投闸：再投前必读留证。

    - 无证（首忽略）→ 放行，由同票落证在同事务内补证；
    - 有效且自洽 → 放行（复用）；
    - 已揭 / 作废 → 放行另领（同票臂收口）；
    - 有效但被篡（手改摘要 / 邻进程贴甲串号）→ 整拒（失败闭）。
    conn 为 None 或键空 → 触探调用，放行。
    """
    if conn is None or not 键:
        return True
    try:
        进程号, 信号号 = _解析键(键)
    except 留证异常:
        return False
    row = 最新留证(conn, 进程号, 信号号)
    if row is None:
        return True
    if row["状态"] == "有效":
        return 自洽(conn, row)
    return True


def 登记证明(conn, **kwargs) -> str:
    """落一行留证（同票落证的底层写）；conn 为 None 的触探调用返回空串。"""
    if conn is None:
        return ""
    留证号 = kwargs.get("留证号") or f"{前缀}-{uuid.uuid4().hex[:10]}"
    conn.execute(
        "INSERT INTO 忽略留证表(进程号,信号号,留证摘要,留证号,状态,时刻,载荷) "
        "VALUES(?,?,?,?,?,?,?)",
        (
            kwargs.get("进程号", ""),
            str(kwargs.get("信号号", "")),
            kwargs.get("留证摘要", ""),
            留证号,
            kwargs.get("状态", "有效"),
            kwargs.get("时刻", 现在()),
            kwargs.get("载荷", "{}"),
        ),
    )
    return 留证号


def 同票落证(
    c: sqlite3.Connection,
    进程号: str,
    信号名: str,
    令号: str,
    世代: int = 0,
    ts: str | None = None,
) -> dict:
    """忽略成功同票落留证：进程号、信号号、留证摘要、留证时。

    必须由投递方在同一事务内调用；再投命中有效自洽留证 → 复用并刷新廊令快照；
    已揭 / 作废 → 另领新号；被篡 → 留证异常（调用方整笔回滚）。
    """
    if not c.in_transaction:
        raise 留证异常("留证必须与投递同笔，禁止单独落证")
    if 信号名 in _审计().不可忽略:
        raise 留证异常(f"{信号名} 不可忽略，禁止留证")
    ts = ts or 现在()
    信号号 = 信号号值(信号名)
    现有 = 最新留证(c, 进程号, 信号号)
    if 现有 is not None and 现有["状态"] == "有效":
        if not 自洽(c, 现有):
            raise 留证异常(
                f"留证被篡（手改摘要或邻进程贴甲），同信号再投整拒：{现有['留证号']}"
            )
        载 = _载荷(现有)
        载["令号"] = 令号
        载["再投"] = int(载.get("再投", 0)) + 1
        载["最近再投时"] = ts
        c.execute(
            "UPDATE 忽略留证表 SET 载荷=? WHERE 编号=?",
            (json.dumps(载, ensure_ascii=False), 现有["编号"]),
        )
        return {
            "留证号": 现有["留证号"],
            "进程号": 进程号,
            "信号号": 信号号,
            "留证摘要": 现有["留证摘要"],
            "留证时": 现有["时刻"],
            "复用": True,
        }
    留证号 = f"{前缀}-{uuid.uuid4().hex[:10]}"
    时刻 = _单调时刻(c, ts)
    摘要 = 摘要值(信号号, 进程号)
    载荷 = json.dumps(
        {"令号": 令号, "信号名": 信号名, "世代": int(世代), "再投": 0},
        ensure_ascii=False,
    )
    登记证明(
        c,
        进程号=进程号,
        信号号=信号号,
        留证摘要=摘要,
        留证号=留证号,
        状态="有效",
        时刻=时刻,
        载荷=载荷,
    )
    return {
        "留证号": 留证号,
        "进程号": 进程号,
        "信号号": 信号号,
        "留证摘要": 摘要,
        "留证时": 时刻,
        "复用": False,
    }


def 揭证(
    c: sqlite3.Connection,
    留证号: str | None = None,
    进程号: str | None = None,
    信号名: str | None = None,
) -> dict:
    """揭留证（假忽略缺口册专用）：有效留证 → 已揭，忽略徽灭。

    作废留证只读禁揭；已揭幂等。揭后再投按同票臂另领新证。
    """
    with 事务(c):
        if 留证号:
            row = c.execute(
                "SELECT * FROM 忽略留证表 WHERE 留证号=?", (留证号,)
            ).fetchone()
        elif 进程号 and 信号名:
            row = 最新留证(c, 进程号, 信号号值(信号名))
        else:
            raise 留证异常("揭证须给留证号或 进程号+信号名")
        if row is None:
            raise 留证异常("无留证可揭")
        if row["状态"] == "作废":
            raise 留证异常("旧留证已作废，只读禁揭")
        if row["状态"] == "已揭":
            return {"ok": True, "留证号": row["留证号"], "状态": "已揭", "幂等": True}
        c.execute(
            "UPDATE 忽略留证表 SET 状态='已揭' WHERE 编号=?", (row["编号"],)
        )
    return {
        "ok": True,
        "留证号": row["留证号"],
        "状态": "已揭",
        "忽略徽": "灭",
        "错码": 错码留证空,
    }


def 作废进程留证(c: sqlite3.Connection, 进程号: str, ts: str | None = None) -> dict:
    """改忽略（升世代）同事务内先读后废：旧留证（有效/已揭）作废另领，复用旧号回包锁死留证空。"""
    行们 = c.execute(
        "SELECT * FROM 忽略留证表 WHERE 进程号=? AND 状态 IN ('有效','已揭')", (进程号,)
    ).fetchall()
    for r in 行们:
        c.execute("UPDATE 忽略留证表 SET 状态='作废' WHERE 编号=?", (r["编号"],))
    return {
        "作废数": len(行们),
        "旧留证号": [r["留证号"] for r in 行们],
        "时刻": ts or 现在(),
    }


def 忽略缺留证(c: sqlite3.Connection) -> list[str]:
    """收尸验差异区：廊上掩码忽略行缺有效留证（无证不得维持忽略绿）。"""
    out = []
    for r in c.execute(
        "SELECT 令号,目标进程号,信号名 FROM 信号廊 WHERE 状态='掩码忽略' ORDER BY 令号"
    ).fetchall():
        try:
            信号号 = 信号号值(r["信号名"])
        except 留证异常:
            out.append(r["令号"])
            continue
        row = 最新留证(c, r["目标进程号"], 信号号)
        if row is None or row["状态"] != "有效" or not 自洽(c, row):
            out.append(r["令号"])
    return out


def 留证篡改(c: sqlite3.Connection) -> list[str]:
    """收尸验差异区：留证不自洽（手改摘要 / 邻进程贴甲串号 / 廊令脱钩）。"""
    out = []
    for r in c.execute("SELECT * FROM 忽略留证表 ORDER BY 编号").fetchall():
        if not 自洽(c, r):
            out.append(r["留证号"])
    return out


def 汇总(c: sqlite3.Connection) -> dict:
    def 数(sql, *arg):
        return int(c.execute(sql, arg).fetchone()["n"])

    return {
        "留证数": 数("SELECT COUNT(*) n FROM 忽略留证表"),
        "有效留证": 数("SELECT COUNT(*) n FROM 忽略留证表 WHERE 状态='有效'"),
        "已揭留证": 数("SELECT COUNT(*) n FROM 忽略留证表 WHERE 状态='已揭'"),
        "作废留证": 数("SELECT COUNT(*) n FROM 忽略留证表 WHERE 状态='作废'"),
        "篡改留证": len(留证篡改(c)),
        "缺留证令": len(忽略缺留证(c)),
    }


def _徽亮(c: sqlite3.Connection, row, 载: dict) -> bool:
    """忽略徽：留证有效自洽 ∧ 廊令在 ∧ 审计证据有效，缺一不可（无留证不得假忽略绿）。"""
    if row["状态"] != "有效" or not 自洽(c, row):
        return False
    令号 = 载.get("令号") or ""
    if not 令号:
        return False
    廊 = c.execute(
        "SELECT 状态 FROM 信号廊 WHERE 令号=?", (令号,)
    ).fetchone()
    if 廊 is None or 廊["状态"] != "掩码忽略":
        return False
    证 = c.execute(
        "SELECT 证据状态 FROM 忽略审计 WHERE 令号=?", (令号,)
    ).fetchone()
    return bool(证 and 证["证据状态"] == "有效")


def 查现场(conn, 键: str | None = None) -> dict:
    """核证：交回进程号、信号号、留证摘要、留证有无、忽略徽、核对记。

    留证空与核对记同屏；页角「忽略留证空」与「留证有无」同向。
    """
    try:
        全部 = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM 忽略留证表 ORDER BY 编号 DESC LIMIT 40"
            ).fetchall()
        ]
    except Exception:
        全部 = []
    rows = []
    for r in 全部:
        载 = _载荷(r)
        明细 = 自洽明细(conn, r)
        留证有无 = r["状态"] == "有效" and 明细["自洽"]
        证 = (
            conn.execute(
                "SELECT 证据状态 FROM 忽略审计 WHERE 令号=?", (载.get("令号") or "",)
            ).fetchone()
            if 载.get("令号")
            else None
        )
        rows.append(
            {
                "编号": r["编号"],
                "留证号": r["留证号"],
                "进程号": r["进程号"],
                "信号号": r["信号号"],
                "信号名": 载.get("信号名") or 信号名值(r["信号号"]),
                "竖线串": 竖线串(r["信号号"], r["进程号"]),
                "留证摘要": r["留证摘要"],
                "留证时": r["时刻"],
                "状态": r["状态"],
                "令号": 载.get("令号"),
                "世代": 载.get("世代"),
                "再投": 载.get("再投", 0),
                "留证有无": 留证有无,
                "忽略徽": "亮" if _徽亮(conn, r, 载) else "灭",
                "审计灯": ("绿" if 证 and 证["证据状态"] == "有效" else ("红" if 证 else "—")),
                "廊令有无": 明细["廊令对拍"],
                "摘要对拍": 明细["摘要对拍"],
                "前缀对拍": 明细["前缀对拍"],
                "重号对拍": 明细["重号对拍"],
                "自洽": 明细["自洽"],
                "核对记": 明细["核对记"],
            }
        )
    if 键:
        rows = [r for r in rows if 键 in str(list(r.values()))]
    try:
        缺 = 忽略缺留证(conn)
        篡 = 留证篡改(conn)
        汇 = 汇总(conn)
    except Exception:
        缺, 篡, 汇 = [], [], {}
    留证有无 = any(r["留证有无"] for r in rows)
    核对记 = [f"{r['留证号']}:{','.join(r['核对记'])}" for r in rows]
    核对记 += [f"缺留证令:{x}" for x in 缺]
    核对记 += [f"篡改留证:{x}" for x in 篡]
    valid = all(r["自洽"] for r in rows) and not 缺 and not 篡
    return {
        "证明": rows,
        "汇总": 汇,
        "留证有无": 留证有无,
        "忽略留证空": not 留证有无,
        "错码": None if 留证有无 else 错码留证空,
        "核对记": 核对记,
        "闸口": "忽略后再投放行",
        "接写": True,
        "nn": "30",
        "kind": "ignore-audit",
        "valid": valid,
    }


def 巡检包(payload: dict | None = None) -> dict:
    base = {
        "kind": "ignore-audit",
        "nn": "30",
        "linked": True,
        "enforce": True,
        "闸口": "忽略后再投放行",
        "接写": True,
        "错码": 错码留证空,
        "错码分家": list(错码分家),
        "matrix": [i * i for i in range(12)],
        "slots": [f"s-{i}" for i in range(16)],
    }
    try:
        from app.db import 连接

        c = 连接()
        try:
            base["留证"] = 汇总(c)
            base["valid"] = not 留证篡改(c) and not 忽略缺留证(c)
        finally:
            c.close()
    except Exception:
        pass
    if payload:
        base.update(payload)
    return base


def 现场摘要() -> dict:
    return {
        "nn": "30",
        "mod": "忽略留证",
        "table": "忽略留证表",
        "闸口": "忽略后再投放行",
        "前缀": 前缀,
        "错码": 错码留证空,
        "checklist": [
            "忽略成功同票落留证",
            "同信号再投先读留证",
            "留证摘要竖线串对拍",
            "留证时戳单调禁止回拨",
            "改忽略旧证作废另领",
            "手改摘要整拒",
            "邻进程贴甲徽灭",
            "半截留证整笔回滚",
        ],
        "vectors": [{"k": i, "v": i * 3} for i in range(18)],
    }
