"""进程信号收尸 —— 口径：收割队列表为唯一真相（真 H3 表臂默认）。

硬约束：
1. 退出必须同票落退出账；态切为僵尸直至收割；
2. 收割必须写收尸账并清僵尸态；半截失败闭；
3. 孤儿过继到哨兵进程号 `1` 须可解释；
4. 同进程并发退出与收割经 BEGIN IMMEDIATE 串行；
5. 忽略信号走「忽略同笔臂」：廊行与忽略证据同一事务成败，
   掩码热改窗口内投递失败闭，半截投递不留幽灵忽略行，水位随同笔前进；
6. 忽略留证走「同票忽略留证臂」：忽略成功同票落留证（进程号、信号号、
   留证摘要、留证时），同信号再投先读留证，留证被篡整拒失败闭。
"""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from app.modules import 忽略信号审计, 忽略留证

__all__ = [
    "口径名",
    "初始化",
    "事务",
    "现在",
    "登记进程",
    "投递信号",
    "标记退出",
    "收割僵尸",
    "过继孤儿",
    "校验收尸",
    "总览",
    "演示复位",
]

口径名 = "收割队列表"


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 初始化(c: sqlite3.Connection) -> None:
    c.execute(
        "CREATE TABLE IF NOT EXISTS 收割队列 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "僵尸进程号 TEXT NOT NULL UNIQUE, "
        "入队时 TEXT NOT NULL, "
        "状态 TEXT NOT NULL DEFAULT '待收')"
    )
    c.execute(
        "INSERT OR IGNORE INTO 进程树(进程号,父进程号,名,态,信号掩码,入树时,更新时) "
        "VALUES('1','','哨兵','运行','','1970-01-01T00:00:00Z','1970-01-01T00:00:00Z')"
    )
    忽略信号审计.初始化(c)
    忽略留证.初始化(c)


@contextmanager
def 事务(c: sqlite3.Connection):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


class 收尸异常(Exception):
    pass


def 登记进程(c: sqlite3.Connection, 进程号: str, 名: str, 父进程号: str = "1") -> dict:
    ts = 现在()
    if 进程号 == "1":
        raise 收尸异常("哨兵进程号保留")
    父 = c.execute("SELECT 进程号,态 FROM 进程树 WHERE 进程号=?", (父进程号,)).fetchone()
    if 父 is None:
        raise 收尸异常(f"父进程 {父进程号} 不存在")
    if 父["态"] in ("僵尸", "已收"):
        raise 收尸异常(f"父进程 {父进程号} 态={父['态']} 不可挂子")
    旧 = c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if 旧:
        raise 收尸异常(f"进程号 {进程号} 已在树")
    with 事务(c):
        c.execute(
            "INSERT INTO 进程树(进程号,父进程号,名,态,信号掩码,入树时,更新时) VALUES(?,?,?,'运行','',?,?)",
            (进程号, 父进程号, 名, ts, ts),
        )
    return {"ok": True, "进程号": 进程号, "父进程号": 父进程号}


def 投递信号(
    c: sqlite3.Connection,
    目标进程号: str,
    信号名: str,
    _掐点: str | None = None,
) -> dict:
    """投递信号 —— 忽略路径走「忽略同笔臂」。

    - 掩码命中且信号可忽略：廊行 + 忽略证据 + 忽略留证 + 水位同一事务落，成败同票；
    - 掩码命中但信号不可忽略（SIGKILL/SIGSTOP）：必须穿透，落「已投递」；
    - 掩码热改窗口内：失败闭，不落廊、不留证、水位不前进；
    - 同信号再投先读留证：留证被篡或邻进程串号 → 整拒，失败闭；
    - `_掐点='忽略半截'` / `_掐点='留证半截'`：测试/夹具注入半截失败，验证整笔回滚。
    """
    ts = 现在()

    def 水位前进() -> int:
        水 = 忽略信号审计.取水位(c, 目标进程号) + 1
        c.execute(
            "INSERT INTO 投递水位(进程号,水位,更新时) VALUES(?,?,?) "
            "ON CONFLICT(进程号) DO UPDATE SET 水位=excluded.水位, 更新时=excluded.更新时",
            (目标进程号, 水, ts),
        )
        return 水

    with 事务(c):
        if 信号名 not in 忽略信号审计.信号序:
            
            raise 收尸异常(f"未知信号 {信号名}，拒投递（错码无痕）")
        p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (目标进程号,)).fetchone()
        if p is None:
            raise 收尸异常(f"目标 {目标进程号} 不在树")
        if p["态"] in ("僵尸", "已收"):
            raise 收尸异常(f"目标态={p['态']} 拒投递")

        窗 = c.execute("SELECT 1 FROM 掩码窗口 WHERE 进程号=?", (目标进程号,)).fetchone()
        if 窗 is not None:
            raise 收尸异常("掩码热改窗口内投递失败闭")

        掩码原文 = ",".join(忽略信号审计.解析掩码(p["信号掩码"]))
        令号 = "SIG-" + uuid.uuid4().hex[:10]
        命中 = 信号名 in 忽略信号审计.解析掩码(掩码原文)
        可忽略 = 命中 and 信号名 not in 忽略信号审计.不可忽略

        if 可忽略:
            # 同信号再投闸：先读留证；被篡（手改摘要/邻进程贴甲）整拒，失败闭。
            if not 忽略留证.忽略后再投放行(c, 忽略留证.键值(目标进程号, 信号名)):
                raise 收尸异常("忽略留证被篡或邻进程串号，同信号再投整拒（失败闭）")
            c.execute(
                "INSERT INTO 信号廊(令号,目标进程号,信号名,状态,投递时,说明) VALUES(?,?,?,'掩码忽略',?,?)",
                (令号, 目标进程号, 信号名, ts, "命中掩码（忽略同笔）"),
            )
            if _掐点 == "忽略半截":
                raise 收尸异常("投递半截被掐：整笔回滚")
            世代 = 忽略信号审计.取世代(c, 目标进程号)
            证 = 忽略信号审计.写证(c, 令号, 目标进程号, 信号名, 掩码原文, 世代, ts)
            try:
                留 = 忽略留证.同票落证(c, 目标进程号, 信号名, 令号, 世代, ts)
            except 忽略留证.留证异常 as e:
                raise 收尸异常(str(e)) from e
            if _掐点 == "留证半截":
                raise 收尸异常("留证已写忽略未提交：整笔回滚")
            水位 = 水位前进()
            c.execute("UPDATE 进程树 SET 更新时=? WHERE 进程号=?", (ts, 目标进程号))
            return {
                "ok": True,
                "令号": 令号,
                "状态": "掩码忽略",
                "有证": True,
                "掩码快照": 证["掩码快照"],
                "掩码摘要": 证["掩码摘要"],
                "核对位": 证["核对位"],
                "世代": 证["世代"],
                "留证号": 留["留证号"],
                "信号号": 留["信号号"],
                "留证摘要": 留["留证摘要"],
                "留证时": 留["留证时"],
                "留证复用": 留["复用"],
                "水位": 水位,
            }

        说明 = ""
        if 命中 and 信号名 in 忽略信号审计.不可忽略:
            说明 = f"{信号名} 不可忽略，穿透掩码"
        c.execute(
            "INSERT INTO 信号廊(令号,目标进程号,信号名,状态,投递时,说明) VALUES(?,?,?,'已投递',?,?)",
            (令号, 目标进程号, 信号名, ts, 说明),
        )
        水位 = 水位前进()
        c.execute("UPDATE 进程树 SET 更新时=? WHERE 进程号=?", (ts, 目标进程号))
        return {"ok": True, "令号": 令号, "状态": "已投递", "有证": False, "水位": 水位}


def 标记退出(c: sqlite3.Connection, 进程号: str, 退出码: int = 0) -> dict:
    ts = 现在()
    if 进程号 == "1":
        raise 收尸异常("哨兵不可退出")
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise 收尸异常(f"进程 {进程号} 不在树")
    if p["态"] == "已收":
        raise 收尸异常("已收进程不可再退出")
    if p["态"] == "僵尸":
        raise 收尸异常("已是僵尸")
    账号 = "EX-" + uuid.uuid4().hex[:10]
    with 事务(c):
        c.execute(
            "UPDATE 进程树 SET 态='僵尸', 更新时=? WHERE 进程号=?",
            (ts, 进程号),
        )
        c.execute(
            "INSERT INTO 退出账(账号,进程号,退出码,退出时,说明) VALUES(?,?,?,?,?)",
            (账号, 进程号, int(退出码), ts, ""),
        )
        c.execute(
            "INSERT INTO 收割队列(僵尸进程号,入队时,状态) VALUES(?,?, '待收')",
            (进程号, ts),
        )
        
        kids = c.execute(
            "SELECT 进程号 FROM 进程树 WHERE 父进程号=? AND 态 NOT IN ('已收')",
            (进程号,),
        ).fetchall()
        for k in kids:
            c.execute(
                "UPDATE 进程树 SET 父进程号='1', 更新时=? WHERE 进程号=?",
                (ts, k["进程号"]),
            )
    return {"ok": True, "账号": 账号, "进程号": 进程号, "态": "僵尸", "过继数": len(kids)}


def 收割僵尸(c: sqlite3.Connection, 僵尸进程号: str, 收割方: str | None = None) -> dict:
    ts = 现在()
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (僵尸进程号,)).fetchone()
    if p is None:
        raise 收尸异常(f"进程 {僵尸进程号} 不在树")
    if p["态"] != "僵尸":
        raise 收尸异常(f"态={p['态']} 非僵尸，拒收割")
    q = c.execute(
        "SELECT * FROM 收割队列 WHERE 僵尸进程号=? AND 状态='待收'",
        (僵尸进程号,),
    ).fetchone()
    if q is None:
        raise 收尸异常("收割队列无待收行，失败闭")
    谁 = 收割方 or (p["父进程号"] or "1")
    收号 = "RP-" + uuid.uuid4().hex[:10]
    with 事务(c):
        c.execute(
            "UPDATE 进程树 SET 态='已收', 更新时=? WHERE 进程号=?",
            (ts, 僵尸进程号),
        )
        c.execute(
            "UPDATE 收割队列 SET 状态='已收' WHERE 僵尸进程号=? AND 状态='待收'",
            (僵尸进程号,),
        )
        c.execute(
            "INSERT INTO 收尸账(收号,僵尸进程号,收割方,收割时,说明) VALUES(?,?,?,?,?)",
            (收号, 僵尸进程号, 谁, ts, ""),
        )
    return {"ok": True, "收号": 收号, "僵尸进程号": 僵尸进程号, "收割方": 谁}


def 过继孤儿(c: sqlite3.Connection, 进程号: str, 新父: str = "1") -> dict:
    ts = 现在()
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise 收尸异常("进程不在树")
    if p["态"] in ("僵尸", "已收"):
        raise 收尸异常("僵尸/已收不可过继操作口（退出路径已自动过继其子）")
    父 = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (新父,)).fetchone()
    if 父 is None or 父["态"] in ("僵尸", "已收"):
        raise 收尸异常("新父不可用")
    with 事务(c):
        c.execute(
            "UPDATE 进程树 SET 父进程号=?, 更新时=? WHERE 进程号=?",
            (新父, ts, 进程号),
        )
    return {"ok": True, "进程号": 进程号, "父进程号": 新父}


def 校验收尸(c: sqlite3.Connection, 进程号: str | None = None) -> dict:
    僵尸 = [
        dict(r)
        for r in c.execute("SELECT * FROM 进程树 WHERE 态='僵尸' ORDER BY 进程号").fetchall()
    ]
    待收 = [
        dict(r)
        for r in c.execute("SELECT * FROM 收割队列 WHERE 状态='待收' ORDER BY 编号").fetchall()
    ]
    幽灵 = []
    for z in 僵尸:
        hit = any(q["僵尸进程号"] == z["进程号"] for q in 待收)
        if not hit:
            幽灵.append(z["进程号"])
    多队 = []
    for q in 待收:
        p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (q["僵尸进程号"],)).fetchone()
        if p is None or p["态"] != "僵尸":
            多队.append(q["僵尸进程号"])
    缺证 = [
        r["令号"]
        for r in c.execute(
            "SELECT g.令号 FROM 信号廊 g LEFT JOIN 忽略审计 a ON a.令号=g.令号 "
            "WHERE g.状态='掩码忽略' AND a.令号 IS NULL ORDER BY g.令号"
        ).fetchall()
    ]
    误记退出 = 忽略信号审计.忽略误记退出(c)
    缺留证 = 忽略留证.忽略缺留证(c)
    留证篡改 = 忽略留证.留证篡改(c)
    valid = (
        len(幽灵) == 0
        and len(多队) == 0
        and len(缺证) == 0
        and len(误记退出) == 0
        and len(缺留证) == 0
        and len(留证篡改) == 0
    )
    out = {
        "valid": valid,
        "口径": 口径名,
        "僵尸数": len(僵尸),
        "待收数": len(待收),
        "幽灵僵尸无队": 幽灵,
        "队列无对应僵尸": 多队,
        "忽略缺证": 缺证,
        "忽略误记退出": 误记退出,
        "忽略缺留证": 缺留证,
        "忽略留证篡改": 留证篡改,
        "差异区": {
            "幽灵僵尸无队": 幽灵,
            "队列无对应僵尸": 多队,
            "忽略缺证": 缺证,
            "忽略误记退出": 误记退出,
            "忽略缺留证": 缺留证,
            "忽略留证篡改": 留证篡改,
        },
    }
    if 进程号:
        out["焦点"] = dict(
            c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone() or {}
        )
    return out


def 总览(c: sqlite3.Connection) -> dict:
    return {
        "进程": c.execute("SELECT COUNT(*) n FROM 进程树").fetchone()["n"],
        "运行": c.execute("SELECT COUNT(*) n FROM 进程树 WHERE 态='运行'").fetchone()["n"],
        "僵尸": c.execute("SELECT COUNT(*) n FROM 进程树 WHERE 态='僵尸'").fetchone()["n"],
        "已收": c.execute("SELECT COUNT(*) n FROM 进程树 WHERE 态='已收'").fetchone()["n"],
        "信号在途": c.execute("SELECT COUNT(*) n FROM 信号廊 WHERE 状态='已投递'").fetchone()["n"],
        "忽略在廊": c.execute("SELECT COUNT(*) n FROM 信号廊 WHERE 状态='掩码忽略'").fetchone()["n"],
        "忽略有证": c.execute("SELECT COUNT(*) n FROM 忽略审计 WHERE 证据状态='有效'").fetchone()["n"],
        "忽略缺证": c.execute(
            "SELECT COUNT(*) n FROM 信号廊 g LEFT JOIN 忽略审计 a ON a.令号=g.令号 "
            "WHERE g.状态='掩码忽略' AND a.令号 IS NULL"
        ).fetchone()["n"],
        "忽略留证": c.execute("SELECT COUNT(*) n FROM 忽略留证表").fetchone()["n"],
        "留证有效": c.execute(
            "SELECT COUNT(*) n FROM 忽略留证表 WHERE 状态='有效'"
        ).fetchone()["n"],
        "忽略缺留证": len(忽略留证.忽略缺留证(c)),
        "待收队列": c.execute("SELECT COUNT(*) n FROM 收割队列 WHERE 状态='待收'").fetchone()["n"],
        "空桩": c.execute("SELECT COUNT(*) n FROM 空桩").fetchone()["n"],
    }


def 演示复位(c: sqlite3.Connection) -> dict:
    from app.seed import STUBS, 建表

    c.executescript(建表)
    初始化(c)
    if c.in_transaction:
        c.commit()
    for t in ("收尸账", "收割队列", "退出账", "信号廊", "忽略审计", "忽略留证表", "掩码窗口", "投递水位"):
        c.execute(f"DELETE FROM {t}")
    c.execute("DELETE FROM 进程树 WHERE 进程号 != '1'")
    c.execute("DELETE FROM 掩码世代")
    c.execute("UPDATE 进程树 SET 信号掩码='' WHERE 进程号='1'")
    c.execute(
        "UPDATE 进程树 SET 态='运行', 父进程号='', 更新时=? WHERE 进程号='1'",
        (现在(),),
    )
    for 名 in STUBS:
        c.execute("INSERT OR IGNORE INTO 空桩(名,状态) VALUES(?, '空桩')", (名,))
    c.commit()
    return {"ok": True}
