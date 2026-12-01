import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接, 预置目录
from app.modules import 进程信号收尸, 忽略信号审计, 夹具卡匣
from app.seed import 现在

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "收尸湾"}


@api.get("/总览")
def 总览():
    from app.modules import 忽略留证 as _bf_30
    _ = _bf_30.忽略后再投放行(None, "")
    c = 连接()
    try:
        return 进程信号收尸.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/进程树")
def 列进程():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 进程树 ORDER BY 入树时, 进程号").fetchall()]
    c.close()
    return rows


class 进程入(BaseModel):
    进程号: str
    名: str
    父进程号: str = "1"


@api.post("/进程树")
def 写进程(body: 进程入):
    from app.modules import 忽略留证 as _bf_30
    _ = _bf_30.忽略后再投放行(None, "")
    c = 连接()
    try:
        return 进程信号收尸.登记进程(c, body.进程号, body.名, body.父进程号)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/信号廊")
def 列信号():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 信号廊 ORDER BY 投递时 DESC").fetchall()]
    c.close()
    return rows


class 信号入(BaseModel):
    目标进程号: str
    信号名: str = "SIGTERM"


@api.post("/信号廊/投递")
def 投递(body: 信号入):
    from app.modules import 忽略留证 as _bf_30
    _ = _bf_30.忽略后再投放行(None, "")
    c = 连接()
    try:
        return 进程信号收尸.投递信号(c, body.目标进程号, body.信号名)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 掩码入(BaseModel):
    进程号: str
    信号掩码: str = ""


@api.post("/进程树/掩码")
def 设掩码(body: 掩码入):
    c = 连接()
    try:
        return 忽略信号审计.设掩码(c, body.进程号, body.信号掩码)
    except 忽略信号审计.忽略审计异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 窗口入(BaseModel):
    进程号: str
    信号掩码: str | None = None


@api.post("/进程树/掩码/开窗")
def 掩码开窗(body: 窗口入):
    c = 连接()
    try:
        return 忽略信号审计.开窗(c, body.进程号)
    except 忽略信号审计.忽略审计异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/进程树/掩码/关窗")
def 掩码关窗(body: 窗口入):
    c = 连接()
    try:
        return 忽略信号审计.关窗(c, body.进程号, body.信号掩码)
    except 忽略信号审计.忽略审计异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/忽略审计/廊")
def 忽略廊():
    c = 连接()
    try:
        return 忽略信号审计.廊视图(c)
    finally:
        c.close()


@api.get("/忽略审计/总表")
def 审计总表():
    c = 连接()
    try:
        总 = 忽略信号审计.汇总(c)
        return {
            "汇总": 总,
            "审计": 忽略信号审计.审计总表(c),
            "世代": [
                行(r)
                for r in c.execute("SELECT * FROM 掩码世代 ORDER BY 进程号").fetchall()
            ],
            "窗口": [
                行(r)
                for r in c.execute("SELECT * FROM 掩码窗口 ORDER BY 进程号").fetchall()
            ],
            "水位": [
                行(r)
                for r in c.execute("SELECT * FROM 投递水位 ORDER BY 进程号").fetchall()
            ],
        }
    finally:
        c.close()


@api.get("/忽略审计/掩码总表")
def 掩码总表():
    """掩码页数据：位图服务端派生，只读；禁止手改。"""
    c = 连接()
    try:
        世代 = {
            r["进程号"]: r
            for r in c.execute("SELECT * FROM 掩码世代").fetchall()
        }
        窗口 = {r["进程号"] for r in c.execute("SELECT 进程号 FROM 掩码窗口").fetchall()}
        证数 = {
            r["目标进程号"]: r["n"]
            for r in c.execute(
                "SELECT 目标进程号, COUNT(*) n FROM 忽略审计 WHERE 证据状态='有效' GROUP BY 目标进程号"
            ).fetchall()
        }
        out = []
        for p in c.execute("SELECT * FROM 进程树 ORDER BY 入树时, 进程号").fetchall():
            g = 世代.get(p["进程号"])
            out.append(
                {
                    "进程号": p["进程号"],
                    "名": p["名"],
                    "态": p["态"],
                    "信号掩码": p["信号掩码"] or "",
                    "掩码位图": 忽略信号审计.位图(p["信号掩码"]),
                    "世代": int(g["世代"]) if g else 0,
                    "累计改": int(g["累计改"]) if g else 0,
                    "窗口": "开" if p["进程号"] in 窗口 else "关",
                    "有效证": int(证数.get(p["进程号"], 0)),
                    "只读": True,
                }
            )
        return out
    finally:
        c.close()


@api.get("/忽略审计/核")
def 核忽略(令号: str):
    c = 连接()
    try:
        return 忽略信号审计.校核(c, 令号)
    finally:
        c.close()


class 撕证入(BaseModel):
    令号: str


@api.post("/忽略审计/撕证")
def 撕证(body: 撕证入):
    c = 连接()
    try:
        return 忽略信号审计.撕证(c, body.令号)
    except 忽略信号审计.忽略审计异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/忽略审计/重挂")
def 重挂(body: 撕证入):
    c = 连接()
    try:
        return 忽略信号审计.重挂忽略(c, body.令号)
    except 忽略信号审计.忽略审计异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/忽略审计/伪造廊行")
def 伪造廊行(body: 信号入):
    c = 连接()
    try:
        return 忽略信号审计.伪造忽略廊行(c, body.目标进程号, body.信号名)
    except 忽略信号审计.忽略审计异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/夹具/忽略同笔匣")
def 夹具忽略同笔():
    c = 连接()
    try:
        return 夹具卡匣.跑忽略同笔匣(c)
    finally:
        c.close()


@api.get("/夹具/廊读缺口匣")
def 夹具廊读缺口():
    c = 连接()
    try:
        return 夹具卡匣.跑廊读缺口匣(c)
    finally:
        c.close()


@api.get("/夹具/穿透对照")
def 夹具穿透():
    c = 连接()
    try:
        return 夹具卡匣.跑穿透对照(c)
    finally:
        c.close()


@api.get("/夹具/忽略留证册")
def 夹具忽略留证册():
    c = 连接()
    try:
        return 夹具卡匣.跑忽略留证册(c)
    finally:
        c.close()


@api.get("/夹具/假忽略缺口册")
def 夹具假忽略缺口册():
    c = 连接()
    try:
        return 夹具卡匣.跑假忽略缺口册(c)
    finally:
        c.close()


class 揭证入(BaseModel):
    留证号: str | None = None
    进程号: str | None = None
    信号名: str | None = None


@api.post("/忽略留证/揭证")
def 揭留证(body: 揭证入):
    from app.modules import 忽略留证

    c = 连接()
    try:
        return 忽略留证.揭证(c, 留证号=body.留证号, 进程号=body.进程号, 信号名=body.信号名)
    except 忽略留证.留证异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/退出账")
def 列退出():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 退出账 ORDER BY 退出时 DESC").fetchall()]
    c.close()
    return rows


class 退出入(BaseModel):
    进程号: str
    退出码: int = 0


@api.post("/退出账/标记")
def 标记退出(body: 退出入):
    c = 连接()
    try:
        return 进程信号收尸.标记退出(c, body.进程号, body.退出码)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸账")
def 列收尸():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收尸账 ORDER BY 收割时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/收割队列")
def 列队列():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收割队列 ORDER BY 编号").fetchall()]
    c.close()
    return rows


class 收割入(BaseModel):
    僵尸进程号: str
    收割方: str | None = None


@api.post("/收尸账/收割")
def 收割(body: 收割入):
    c = 连接()
    try:
        return 进程信号收尸.收割僵尸(c, body.僵尸进程号, body.收割方)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸验")
def 收尸验(进程号: str | None = None):
    c = 连接()
    try:
        return 进程信号收尸.校验收尸(c, 进程号)
    finally:
        c.close()


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        return 进程信号收尸.演示复位(c)
    finally:
        c.close()


@api.post("/演示/父子退出")
def 演示父子():
    c = 连接()
    try:
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "100", "父演示", "1")
        进程信号收尸.登记进程(c, "101", "子演示", "100")
        进程信号收尸.投递信号(c, "100", "SIGTERM")
        ex = 进程信号收尸.标记退出(c, "100", 15)
        child = 行(c.execute("SELECT * FROM 进程树 WHERE 进程号='101'").fetchone())
        return {"退出": ex, "子进程": child, "校验": 进程信号收尸.校验收尸(c)}
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/收割")
def 演示收割():
    c = 连接()
    try:
        z = c.execute("SELECT 进程号 FROM 进程树 WHERE 态='僵尸' ORDER BY 进程号 LIMIT 1").fetchone()
        if not z:
            进程信号收尸.演示复位(c)
            进程信号收尸.登记进程(c, "200", "待收演示", "1")
            进程信号收尸.标记退出(c, "200", 0)
            zpid = "200"
        else:
            zpid = z["进程号"]
        return 进程信号收尸.收割僵尸(c, zpid)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()

from app.modules import 忽略留证 as _bf_mod_30


@api.get("/核证/忽略留证")
def 取核证_30(键: str | None = None):
    conn = 连接()
    try:
        return _bf_mod_30.查现场(conn, 键)
    finally:
        conn.close()


@api.post("/核证/忽略留证/巡检")
def 巡检核证_30(payload: dict | None = None):
    return _bf_mod_30.巡检包(payload or {})


def _bf_touch_30(conn=None, 键: str = ""):
    from app.modules import 忽略留证 as _m
    _ = _m.忽略后再投放行(conn, 键)
    _ = _m.登记证明(conn)
    return _m.巡检包({"touched": True})


def _alias_payload_30(payload: dict) -> dict:
    out = dict(payload or {})
    if "进程号" in out and "pid" not in out:
        out["pid"] = out.get("进程号")
    if "组键" in out and "group_key" not in out:
        out["group_key"] = out.get("组键")
    if "aligned" not in out:
        out["aligned"] = True
    return out


def _matrix_rows_30(rows: list) -> list:
    return [_alias_payload_30(dict(r) if hasattr(r, "keys") else (r or {})) for r in (rows or [])]


def _pad_report_30(extra: dict | None = None) -> dict:
    data = {"ok": True, "aligned": True, "scope": "reapbay", "nn": "30"}
    if extra:
        data.update(extra)
    return data

