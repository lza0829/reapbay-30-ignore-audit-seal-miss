"""忽略信号审计 —— 选定「忽略同笔臂」。

口径（钉死一侧）：忽略证据与投递同一事务成败，证据只落审计表一侧，
信号廊行按 `令号` 单向引用；廊读口只读审计证据，不得自行宣称已忽略。

硬约束：
1. 因掩码忽略而未生效的投递，必须在同一事务内留下可核忽略证据（同笔成败）；
2. 无证据不得显示「已忽略」成功；撕证后重挂整拒，已忽略灯熄灭；
3. 掩码热改窗口内投递失败闭：不落廊、不留证、水位不前进；
4. 投递半截被掐整笔回滚，廊上不留幽灵忽略行，水位退回投递前；
5. 不可忽略信号（SIGKILL / SIGSTOP）即使命中掩码也必须穿透；
6. 证据按令号隔离，邻令禁串；升世代后旧审计只读；
7. 忽略不计退出，收尸验差异区与退出账分列；
8. 忽略留证焊进同信号再投闸：忽略成功同票落留证，再投与改忽略先读留证，
   无有效留证已忽略灯禁假亮（见 `忽略留证` 模块）。
"""

from __future__ import annotations

import hashlib
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

__all__ = [
    "启用",
    "名",
    "信号序",
    "不可忽略",
    "忽略审计异常",
    "初始化",
    "现在",
    "事务",
    "解析掩码",
    "位图",
    "摘要值",
    "核对位值",
    "取世代",
    "取水位",
    "写证",
    "设掩码",
    "开窗",
    "关窗",
    "校核",
    "廊视图",
    "审计总表",
    "撕证",
    "重挂忽略",
    "汇总",
    "忽略误记退出",
    "伪造忽略廊行",
]

启用 = True
名 = "忽略信号审计"


信号序 = (
    "SIGHUP", "SIGINT", "SIGQUIT", "SIGILL", "SIGTRAP", "SIGABRT", "SIGBUS", "SIGFPE",
    "SIGKILL", "SIGUSR1", "SIGSEGV", "SIGUSR2", "SIGPIPE", "SIGALRM", "SIGTERM", "SIGSTKFLT",
    "SIGCHLD", "SIGCONT", "SIGSTOP", "SIGTSTP", "SIGTTIN", "SIGTTOU", "SIGURG", "SIGXCPU",
    "SIGXFSZ", "SIGVTALRM", "SIGPROF", "SIGWINCH", "SIGIO", "SIGPWR", "SIGSYS", "SIGRTMIN",
)


不可忽略 = frozenset({"SIGKILL", "SIGSTOP"})

建表 = """
CREATE TABLE IF NOT EXISTS 忽略审计 (
  令号 TEXT PRIMARY KEY,
  目标进程号 TEXT NOT NULL,
  信号名 TEXT NOT NULL,
  掩码原文 TEXT NOT NULL,
  掩码快照 TEXT NOT NULL,
  掩码摘要 TEXT NOT NULL,
  世代 INTEGER NOT NULL DEFAULT 0,
  核对位 TEXT NOT NULL,
  证据状态 TEXT NOT NULL DEFAULT '有效',
  记录时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 掩码世代 (
  进程号 TEXT PRIMARY KEY,
  世代 INTEGER NOT NULL DEFAULT 0,
  累计改 INTEGER NOT NULL DEFAULT 0,
  更新时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 掩码窗口 (
  进程号 TEXT PRIMARY KEY,
  开启时 TEXT NOT NULL,
  信号掩码 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 投递水位 (
  进程号 TEXT PRIMARY KEY,
  水位 INTEGER NOT NULL DEFAULT 0,
  更新时 TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS 忽略审计_目标 ON 忽略审计(目标进程号);
"""


class 忽略审计异常(Exception):
    pass


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def 事务(c: sqlite3.Connection):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


def 初始化(c: sqlite3.Connection) -> None:
    c.executescript(建表)


def 解析掩码(掩码原文: str | None) -> list[str]:
    return [x.strip() for x in (掩码原文 or "").split(",") if x.strip()]


def 位图(掩码原文: str | None) -> str:
    """把掩码原文拍成 8 位十六进制位图；未知信号名不计位。"""
    位 = 0
    for 信号 in 解析掩码(掩码原文):
        try:
            位 |= 1 << 信号序.index(信号)
        except ValueError:
            continue
    return f"{位:08X}"


def 摘要值(令号: str, 目标进程号: str, 信号名: str, 掩码原文: str, 掩码快照: str, 世代: int) -> str:
    料 = "\n".join([令号, 目标进程号, 信号名, 掩码原文, 掩码快照, str(世代)])
    return hashlib.sha256(料.encode("utf-8")).hexdigest()


def 核对位值(令号: str, 掩码摘要: str) -> str:
    return hashlib.sha256(f"{令号}:{掩码摘要}".encode("utf-8")).hexdigest()[:8].upper()


def 取世代(c: sqlite3.Connection, 进程号: str) -> int:
    行 = c.execute("SELECT 世代 FROM 掩码世代 WHERE 进程号=?", (进程号,)).fetchone()
    return int(行["世代"]) if 行 else 0


def 取水位(c: sqlite3.Connection, 进程号: str) -> int:
    行 = c.execute("SELECT 水位 FROM 投递水位 WHERE 进程号=?", (进程号,)).fetchone()
    return int(行["水位"]) if 行 else 0


def 写证(
    c: sqlite3.Connection,
    令号: str,
    目标进程号: str,
    信号名: str,
    掩码原文: str,
    世代: int,
    ts: str,
) -> dict:
    """写忽略证据。必须由调用方在投递同一事务内调用（硬约束 1）。"""
    if not c.in_transaction:
        raise 忽略审计异常("忽略证必须与投递同笔，禁止单独落证")
    if 信号名 in 不可忽略:
        raise 忽略审计异常(f"{信号名} 不可忽略，禁止留忽略证")
    快照 = 位图(掩码原文)
    摘要 = 摘要值(令号, 目标进程号, 信号名, 掩码原文, 快照, 世代)
    核对 = 核对位值(令号, 摘要)
    c.execute(
        "INSERT INTO 忽略审计(令号,目标进程号,信号名,掩码原文,掩码快照,掩码摘要,世代,核对位,证据状态,记录时) "
        "VALUES(?,?,?,?,?,?,?,?,'有效',?)",
        (令号, 目标进程号, 信号名, 掩码原文, 快照, 摘要, int(世代), 核对, ts),
    )
    return {
        "令号": 令号,
        "掩码原文": 掩码原文,
        "掩码快照": 快照,
        "掩码摘要": 摘要,
        "世代": int(世代),
        "核对位": 核对,
    }


def _校验信号名(掩码: str) -> str:
    名表 = 解析掩码(掩码)
    未知 = [x for x in 名表 if x not in 信号序]
    if 未知:
        raise 忽略审计异常(f"未知信号 {未知}（错码忽略无痕）")
    
    return ",".join(dict.fromkeys(名表))


def _写世代(c: sqlite3.Connection, 进程号: str, 世代: int, 累计改: int, ts: str) -> None:
    c.execute(
        "INSERT INTO 掩码世代(进程号,世代,累计改,更新时) VALUES(?,?,?,?) "
        "ON CONFLICT(进程号) DO UPDATE SET 世代=excluded.世代, 累计改=excluded.累计改, 更新时=excluded.更新时",
        (进程号, int(世代), int(累计改), ts),
    )


def 设掩码(c: sqlite3.Connection, 进程号: str, 信号掩码: str) -> dict:
    _ = _bf_gate_30(None, "")
    ts = 现在()
    规范 = _校验信号名(信号掩码)
    with 事务(c):
        行 = c.execute("SELECT 信号掩码 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
        if 行 is None:
            raise 忽略审计异常(f"进程 {进程号} 不在树")
        旧 = 行["信号掩码"] or ""
        世代 = 取世代(c, 进程号)
        累计 = c.execute("SELECT 累计改 FROM 掩码世代 WHERE 进程号=?", (进程号,)).fetchone()
        累计 = int(累计["累计改"]) if 累计 else 0
        if 规范 != 旧:
            世代 += 1
            累计 += 1
            c.execute("UPDATE 进程树 SET 信号掩码=?, 更新时=? WHERE 进程号=?", (规范, ts, 进程号))
            _写世代(c, 进程号, 世代, 累计, ts)
            # 改忽略先读留证：旧留证作废另领，复用旧号回包锁死留证空。
            from app.modules import 忽略留证

            忽略留证.作废进程留证(c, 进程号, ts)
        else:
            _写世代(c, 进程号, 世代, 累计, ts)
    return {"ok": True, "进程号": 进程号, "信号掩码": 规范, "掩码位图": 位图(规范), "世代": 世代}


def 开窗(c: sqlite3.Connection, 进程号: str) -> dict:
    ts = 现在()
    with 事务(c):
        行 = c.execute("SELECT 信号掩码 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
        if 行 is None:
            raise 忽略审计异常(f"进程 {进程号} 不在树")
        c.execute(
            "INSERT OR REPLACE INTO 掩码窗口(进程号,开启时,信号掩码) VALUES(?,?,?)",
            (进程号, ts, 行["信号掩码"] or ""),
        )
    return {"ok": True, "进程号": 进程号, "窗口": "开"}


def 关窗(c: sqlite3.Connection, 进程号: str, 信号掩码: str | None = None) -> dict:
    with 事务(c):
        窗 = c.execute("SELECT * FROM 掩码窗口 WHERE 进程号=?", (进程号,)).fetchone()
        if 窗 is None:
            raise 忽略审计异常(f"进程 {进程号} 无热改窗口")
        if 信号掩码 is not None:
            规范 = _校验信号名(信号掩码)
            ts = 现在()
            世代 = 取世代(c, 进程号)
            累计行 = c.execute("SELECT 累计改 FROM 掩码世代 WHERE 进程号=?", (进程号,)).fetchone()
            累计 = int(累计行["累计改"]) if 累计行 else 0
            旧行 = c.execute("SELECT 信号掩码 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
            旧 = 旧行["信号掩码"] if 旧行 else ""
            if 规范 != (旧 or ""):
                世代 += 1
                累计 += 1
                c.execute("UPDATE 进程树 SET 信号掩码=?, 更新时=? WHERE 进程号=?", (规范, ts, 进程号))
                from app.modules import 忽略留证

                忽略留证.作废进程留证(c, 进程号, ts)
            _写世代(c, 进程号, 世代, 累计, ts)
        c.execute("DELETE FROM 掩码窗口 WHERE 进程号=?", (进程号,))
    return {"ok": True, "进程号": 进程号, "窗口": "关"}


def _审计自洽(令号: str, 目标进程号: str, 信号名: str, a: sqlite3.Row) -> dict:
    快照对拍 = a["掩码快照"] == 位图(a["掩码原文"])
    期望摘要 = 摘要值(a["令号"], a["目标进程号"], a["信号名"], a["掩码原文"], a["掩码快照"], int(a["世代"]))
    摘要对拍 = a["掩码摘要"] == 期望摘要
    核对对拍 = a["核对位"] == 核对位值(a["令号"], a["掩码摘要"])
    同令 = a["令号"] == 令号
    同目标 = a["目标进程号"] == 目标进程号
    同信号 = a["信号名"] == 信号名
    有效 = 快照对拍 and 摘要对拍 and 核对对拍 and 同令 and 同目标 and 同信号
    return {
        "快照对拍": 快照对拍,
        "摘要对拍": 摘要对拍,
        "核对位对拍": 核对对拍,
        "同令": 同令,
        "同目标": 同目标,
        "同信号": 同信号,
        "自洽": 有效,
    }


def 校核(c: sqlite3.Connection, 令号: str) -> dict:
    """按令号取：忽略态、证据有无、掩码摘要、核对位、快照对拍、灯色。"""
    廊 = c.execute("SELECT * FROM 信号廊 WHERE 令号=?", (令号,)).fetchone()
    证 = c.execute("SELECT * FROM 忽略审计 WHERE 令号=?", (令号,)).fetchone()
    if 廊 is None:
        return {
            "valid": False,
            "令号": 令号,
            "忽略态": "无令",
            "有证": False,
            "证据状态": "无",
            "审计灯": "红",
            "已忽略灯": "灭",
            "说明": "信号廊无此令号",
        }

    目标 = 廊["目标进程号"]
    当前世代 = 取世代(c, 目标)
    基础 = {
        "令号": 令号,
        "目标进程号": 目标,
        "信号名": 廊["信号名"],
        "廊状态": 廊["状态"],
        "投递时": 廊["投递时"],
        "水位": 取水位(c, 目标),
        "当前世代": 当前世代,
    }
    忽略 = 廊["状态"] == "掩码忽略"

    from app.modules import 忽略留证

    留证有效 = False
    留证自洽 = False
    if 忽略:
        try:
            留 = 忽略留证.最新留证(c, 目标, 忽略留证.信号号值(廊["信号名"]))
        except 忽略留证.留证异常:
            留 = None
        留证自洽 = bool(留) and 忽略留证.自洽(c, 留)
        留证有效 = bool(留) and 留["状态"] == "有效" and 留证自洽
        基础.update(
            {
                "留证号": 留["留证号"] if 留 else None,
                "留证摘要": 留["留证摘要"] if 留 else None,
                "留证时": 留["时刻"] if 留 else None,
                "留证状态": 留["状态"] if 留 else "无",
                "留证有无": 留证有效,
                "留证对拍": 留证自洽,
            }
        )

    if not 忽略:
        
        if 证 is None:
            基础.update(
                {
                    "valid": True,
                    "忽略态": "非忽略",
                    "有证": False,
                    "证据状态": "无",
                    "审计灯": "—",
                    "已忽略灯": "灭",
                    "说明": "非忽略投递，不设忽略灯",
                }
            )
            return 基础
        自洽 = _审计自洽(令号, 目标, 廊["信号名"], 证)
        基础.update(
            {
                "valid": False,
                "忽略态": "伪证",
                "有证": 证["证据状态"] == "有效",
                "证据状态": 证["证据状态"],
                "掩码快照": 证["掩码快照"],
                "掩码摘要": 证["掩码摘要"],
                "核对位": 证["核对位"],
                "世代": int(证["世代"]),
                "快照对拍": 自洽["快照对拍"],
                "审计灯": "红",
                "已忽略灯": "灭",
                "说明": "非忽略令携带忽略证，整拒",
            }
        )
        return 基础

    if 证 is None:
        基础.update(
            {
                "valid": False,
                "忽略态": "缺证",
                "有证": False,
                "证据状态": "缺",
                "审计灯": "红",
                "已忽略灯": "灭",
                "说明": "廊行标忽略但审计无证，已忽略灯禁假亮",
            }
        )
        return 基础

    自洽 = _审计自洽(令号, 目标, 廊["信号名"], 证)
    if 证["证据状态"] != "有效":
        状态 = "已撕"
        说明 = "忽略证已撕，已忽略灯熄灭"
        有效 = False
    elif not 自洽["自洽"]:
        状态 = "篡改"
        说明 = "忽略证与令号/掩码/核对位不自洽，整拒"
        有效 = False
    else:
        状态 = "有效"
        说明 = "忽略证可核"
        有效 = True

    if 有效 and not 留证有效:
        说明 += "；留证缺失或被篡，已忽略灯禁假亮"
    旧世代 = int(证["世代"]) < 当前世代
    基础.update(
        {
            "valid": 有效,
            "忽略态": 状态,
            "有证": 有效,
            "证据状态": 证["证据状态"],
            "掩码原文": 证["掩码原文"],
            "掩码快照": 证["掩码快照"],
            "掩码摘要": 证["掩码摘要"],
            "核对位": 证["核对位"],
            "世代": int(证["世代"]),
            "旧世代": 旧世代,
            "只读": 旧世代,
            "快照对拍": 自洽["快照对拍"],
            "摘要对拍": 自洽["摘要对拍"],
            "核对位对拍": 自洽["核对位对拍"],
            "审计灯": "绿" if 有效 else "红",
            "已忽略灯": "亮" if (有效 and 留证有效) else "灭",
            "说明": 说明,
        }
    )
    return 基础


def 廊视图(c: sqlite3.Connection) -> list[dict]:
    """一条 LEFT JOIN 同时取廊行与忽略快照，保证令号与证据同屏原子刷新。"""
    from app.modules import 忽略留证

    世代表 = {
        r["进程号"]: int(r["世代"])
        for r in c.execute("SELECT 进程号,世代 FROM 掩码世代").fetchall()
    }
    窗口表 = {r["进程号"] for r in c.execute("SELECT 进程号 FROM 掩码窗口").fetchall()}
    行们 = c.execute(
        "SELECT g.令号, g.目标进程号, g.信号名, g.状态, g.投递时, g.说明, "
        "       a.掩码原文 AS 证_掩码原文, a.掩码快照 AS 证_掩码快照, "
        "       a.掩码摘要 AS 证_掩码摘要, a.核对位 AS 证_核对位, "
        "       a.世代 AS 证_世代, a.证据状态 AS 证_证据状态 "
        "FROM 信号廊 g LEFT JOIN 忽略审计 a ON a.令号 = g.令号 "
        "ORDER BY g.投递时 DESC, g.令号"
    ).fetchall()
    out = []
    for r in 行们:
        项 = {
            "令号": r["令号"],
            "目标进程号": r["目标进程号"],
            "信号名": r["信号名"],
            "状态": r["状态"],
            "投递时": r["投递时"],
            "说明": r["说明"],
            "窗口": "开" if r["目标进程号"] in 窗口表 else "关",
            "水位": 取水位(c, r["目标进程号"]),
        }
        if r["状态"] != "掩码忽略":
            if r["证_证据状态"] is None:
                项.update({"忽略态": "非忽略", "有证": False, "审计灯": "—", "已忽略灯": "灭"})
            else:
                项.update(
                    {
                        "忽略态": "伪证",
                        "有证": r["证_证据状态"] == "有效",
                        "掩码快照": r["证_掩码快照"],
                        "掩码摘要": r["证_掩码摘要"],
                        "核对位": r["证_核对位"],
                        "世代": r["证_世代"],
                        "审计灯": "红",
                        "已忽略灯": "灭",
                    }
                )
            out.append(项)
            continue

        if r["证_证据状态"] is None:
            项.update({"忽略态": "缺证", "有证": False, "审计灯": "红", "已忽略灯": "灭"})
            out.append(项)
            continue

        try:
            留 = 忽略留证.最新留证(c, r["目标进程号"], 忽略留证.信号号值(r["信号名"]))
        except 忽略留证.留证异常:
            留 = None
        留证自洽 = bool(留) and 忽略留证.自洽(c, 留)
        留证有效 = bool(留) and 留["状态"] == "有效" and 留证自洽
        项.update(
            {
                "留证号": 留["留证号"] if 留 else None,
                "留证摘要": 留["留证摘要"] if 留 else None,
                "留证时": 留["时刻"] if 留 else None,
                "留证状态": 留["状态"] if 留 else "无",
                "留证有无": 留证有效,
                "留证对拍": 留证自洽,
            }
        )
        世代 = int(r["证_世代"]) if r["证_世代"] is not None else 0
        旧 = 世代 < 世代表.get(r["目标进程号"], 0)
        管理 = {
            "掩码原文": r["证_掩码原文"],
            "掩码快照": r["证_掩码快照"],
            "掩码摘要": r["证_掩码摘要"],
            "核对位": r["证_核对位"],
            "世代": 世代,
            "旧世代": 旧,
            "只读": 旧,
        }
        if r["证_证据状态"] != "有效":
            项.update(管理)
            项.update({"忽略态": "已撕", "有证": False, "审计灯": "红", "已忽略灯": "灭"})
        else:

            自洽 = (
                r["证_掩码快照"] == 位图(r["证_掩码原文"])
                and r["证_掩码摘要"]
                == 摘要值(r["令号"], r["目标进程号"], r["信号名"], r["证_掩码原文"], r["证_掩码快照"], 世代)
                and r["证_核对位"] == 核对位值(r["令号"], r["证_掩码摘要"])
            )
            if 自洽:
                项.update(管理)
                项.update(
                    {
                        "忽略态": "有效",
                        "有证": True,
                        "审计灯": "绿",
                        "已忽略灯": "亮" if 留证有效 else "灭",
                    }
                )
            else:
                项.update(管理)
                项.update({"忽略态": "篡改", "有证": False, "审计灯": "红", "已忽略灯": "灭"})
        out.append(项)
    return out


def 审计总表(c: sqlite3.Connection) -> list[dict]:
    行们 = c.execute("SELECT * FROM 忽略审计 ORDER BY 记录时 DESC, 令号").fetchall()
    世代表 = {
        r["进程号"]: int(r["世代"])
        for r in c.execute("SELECT 进程号,世代 FROM 掩码世代").fetchall()
    }
    out = []
    for a in 行们:
        自洽 = _审计自洽(a["令号"], a["目标进程号"], a["信号名"], a)
        旧 = int(a["世代"]) < 世代表.get(a["目标进程号"], 0)
        out.append(
            {
                "令号": a["令号"],
                "目标进程号": a["目标进程号"],
                "信号名": a["信号名"],
                "掩码原文": a["掩码原文"],
                "掩码快照": a["掩码快照"],
                "掩码摘要": a["掩码摘要"],
                "核对位": a["核对位"],
                "世代": int(a["世代"]),
                "旧世代": 旧,
                "只读": 旧,
                "证据状态": a["证据状态"],
                "记录时": a["记录时"],
                "自洽": 自洽["自洽"],
                "快照对拍": 自洽["快照对拍"],
            }
        )
    return out


def 撕证(c: sqlite3.Connection, 令号: str) -> dict:
    with 事务(c):
        a = c.execute("SELECT * FROM 忽略审计 WHERE 令号=?", (令号,)).fetchone()
        if a is None:
            raise 忽略审计异常("无忽略证可撕")
        if int(a["世代"]) < 取世代(c, a["目标进程号"]):
            raise 忽略审计异常("旧世代审计只读，禁撕")
        if a["证据状态"] == "已撕":
            return {"ok": True, "令号": 令号, "证据状态": "已撕", "幂等": True}
        c.execute("UPDATE 忽略审计 SET 证据状态='已撕' WHERE 令号=?", (令号,))
    return {"ok": True, "令号": 令号, "证据状态": "已撕", "已忽略灯": "灭"}


def 重挂忽略(c: sqlite3.Connection, 令号: str) -> dict:
    """撕证后再挂已忽略：按忽略同笔臂整拒。"""
    with 事务(c):
        廊 = c.execute("SELECT * FROM 信号廊 WHERE 令号=?", (令号,)).fetchone()
        if 廊 is None:
            raise 忽略审计异常("令号不在信号廊，禁止凭空挂已忽略")
        if 廊["状态"] != "掩码忽略":
            raise 忽略审计异常("非忽略令不可改挂已忽略")
        a = c.execute("SELECT * FROM 忽略审计 WHERE 令号=?", (令号,)).fetchone()
        if a is None:
            raise 忽略审计异常("无证据禁挂已忽略")
        if a["证据状态"] != "有效":
            raise 忽略审计异常("撕证后重挂已忽略整拒")
        if int(a["世代"]) < 取世代(c, a["目标进程号"]):
            raise 忽略审计异常("旧世代审计只读，禁重挂")
        if not _审计自洽(令号, 廊["目标进程号"], 廊["信号名"], a)["自洽"]:
            raise 忽略审计异常("忽略证不自洽，重挂整拒")
        from app.modules import 忽略留证

        留 = 忽略留证.最新留证(c, 廊["目标进程号"], 忽略留证.信号号值(廊["信号名"]))
        if not (留 and 留["状态"] == "有效" and 忽略留证.自洽(c, 留)):
            raise 忽略审计异常("留证缺失或被篡，无留证禁挂已忽略")
    return {"ok": True, "令号": 令号, "忽略态": "有效", "已忽略灯": "亮"}


def 汇总(c: sqlite3.Connection) -> dict:
    总令 = c.execute("SELECT COUNT(*) n FROM 信号廊").fetchone()["n"]
    忽略令 = c.execute("SELECT COUNT(*) n FROM 信号廊 WHERE 状态='掩码忽略'").fetchone()["n"]
    审计证 = c.execute("SELECT COUNT(*) n FROM 忽略审计").fetchone()["n"]
    有效证 = c.execute("SELECT COUNT(*) n FROM 忽略审计 WHERE 证据状态='有效'").fetchone()["n"]
    已撕 = c.execute("SELECT COUNT(*) n FROM 忽略审计 WHERE 证据状态='已撕'").fetchone()["n"]
    缺证 = c.execute(
        "SELECT COUNT(*) n FROM 信号廊 g LEFT JOIN 忽略审计 a ON a.令号=g.令号 "
        "WHERE g.状态='掩码忽略' AND a.令号 IS NULL"
    ).fetchone()["n"]
    伪证 = c.execute(
        "SELECT COUNT(*) n FROM 信号廊 g JOIN 忽略审计 a ON a.令号=g.令号 "
        "WHERE g.状态!='掩码忽略'"
    ).fetchone()["n"]
    退出账 = c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"]
    from app.modules import 忽略留证

    缺留证 = 忽略留证.忽略缺留证(c)
    留证篡 = 忽略留证.留证篡改(c)
    留证汇 = 忽略留证.汇总(c)
    return {
        "总令数": 总令,
        "忽略令数": 忽略令,
        "审计证数": 审计证,
        "有效证数": 有效证,
        "已撕证数": 已撕,
        "缺证数": 缺证,
        "伪证数": 伪证,
        "留证数": 留证汇["留证数"],
        "有效留证": 留证汇["有效留证"],
        "缺留证数": len(缺留证),
        "留证篡改数": len(留证篡),
        "退出账数": 退出账,
        "说明": "忽略不计退出；忽略证据与投递同笔；无留证不得维持忽略绿",
        "valid": 缺证 == 0 and 伪证 == 0 and len(缺留证) == 0 and len(留证篡) == 0,
    }


def 忽略误记退出(c: sqlite3.Connection) -> list[str]:
    """收尸验差异区：忽略不得记成退出。

    以退出账 `说明` 的「忽略」标记与忽略证据令号为凭：
    - 退出账自述忽略（误记）；
    - 忽略证 `令号` 被写进退出账说明（串账）。
    """
    命中: list[str] = []
    for e in c.execute("SELECT 账号,进程号,说明 FROM 退出账 ORDER BY 账号").fetchall():
        说明 = e["说明"] or ""
        if "忽略" in 说明:
            命中.append(f"退出账:{e['账号']}")
    for a in c.execute("SELECT 令号 FROM 忽略审计 ORDER BY 令号").fetchall():
        if c.execute(
            "SELECT 1 FROM 退出账 WHERE 说明 LIKE ? LIMIT 1", (f"%{a['令号']}%",)
        ).fetchone():
            命中.append(f"串账:{a['令号']}")
    return 命中


def 伪造忽略廊行(c: sqlite3.Connection, 目标进程号: str, 信号名: str = "SIGTERM") -> dict:
    """夹具/负例专用：只落廊行、不落证据，模拟廊读缺口或外部篡改。"""
    ts = 现在()
    令号 = "SIG-" + uuid.uuid4().hex[:10]
    with 事务(c):
        c.execute(
            "INSERT INTO 信号廊(令号,目标进程号,信号名,状态,投递时,说明) "
            "VALUES(?,?,?,'掩码忽略',?,?)",
            (令号, 目标进程号, 信号名, ts, "无证伪廊（夹具）"),
        )
    return {"ok": True, "令号": 令号, "状态": "掩码忽略", "有证": False}


def _bf_gate_30(conn=None, 键: str = ""):
    from app.modules import 忽略留证 as _proof
    ok = _proof.忽略后再投放行(conn, 键)
    _ = _proof.登记证明(conn)
    return ok


def _bf_report_30(extra: dict | None = None) -> dict:
    from app.modules import 忽略留证 as _proof
    data = _proof.巡检包({"scope": "reapbay", "nn": "30"})
    if extra:
        data.update(extra)
    return data

