import hashlib
import os
import tempfile
import threading
import unittest
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-proof-test-")
os.environ.setdefault(
    "预置目录", str(Path(__file__).resolve().parent.parent.parent / "fixtures")
)

from app import seed
from app.db import 连接
from app.modules import 忽略信号审计, 忽略留证, 进程信号收尸, 夹具卡匣


class 底座(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "10", "worker", "1")
        c.close()

    def 库(self):
        c = 连接()
        self.addCleanup(c.close)
        return c

    def 忽略一发(self, c, 进程号="10", 信号名="SIGTERM"):
        忽略信号审计.设掩码(c, 进程号, 信号名)
        return 进程信号收尸.投递信号(c, 进程号, 信号名)


class 真忽略册(底座):
    """真忽略例「忽略后再投」：忽略成功同票落留证，再投先读留证。"""

    def test_忽略成功同票落留证(self):
        c = self.库()
        r = self.忽略一发(c)
        self.assertEqual(r["状态"], "掩码忽略")
        self.assertTrue(r["留证号"].startswith("忽留-"))
        self.assertEqual(r["信号号"], str(忽略信号审计.信号序.index("SIGTERM") + 1))
        self.assertEqual(r["留证摘要"], 忽略留证.摘要值(r["信号号"], "10"))
        self.assertTrue(r["留证时"])
        self.assertFalse(r["留证复用"])
        行 = c.execute("SELECT * FROM 忽略留证表 WHERE 留证号=?", (r["留证号"],)).fetchone()
        self.assertEqual(行["进程号"], "10")
        self.assertEqual(行["信号号"], r["信号号"])
        self.assertEqual(行["状态"], "有效")

    def test_留证摘要竖线串对拍_徽色禁代摘要(self):
        c = self.库()
        r = self.忽略一发(c)
        串 = 忽略留证.竖线串(r["信号号"], "10")
        self.assertEqual(串, f"{r['信号号']}|10")
        期望 = hashlib.sha256(串.encode("utf-8")).hexdigest()
        self.assertEqual(r["留证摘要"], 期望)

        self.assertRegex(r["留证摘要"], r"^[0-9a-f]{64}$")
        self.assertNotIn(r["留证摘要"], ("绿", "亮", "红", "灭"))

    def test_同信号再投读留证复用(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        a = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        b = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertFalse(a["留证复用"])
        self.assertTrue(b["留证复用"])
        self.assertEqual(a["留证号"], b["留证号"])
        self.assertGreaterEqual(b["留证时"], a["留证时"])
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 忽略留证表").fetchone()["n"], 1
        )
        self.assertEqual(忽略信号审计.取水位(c, "10"), 2)

    def test_核证交回字段与同源(self):
        c = self.库()
        r = self.忽略一发(c)
        证 = 忽略留证.查现场(c)
        self.assertTrue(证["valid"])
        self.assertTrue(证["留证有无"])
        self.assertFalse(证["忽略留证空"])
        self.assertTrue(证["核对记"])
        行 = 证["证明"][0]
        for 键 in ("进程号", "信号号", "留证摘要", "留证有无", "忽略徽", "核对记"):
            self.assertIn(键, 行)
        self.assertEqual(行["进程号"], "10")
        self.assertEqual(行["留证摘要"], r["留证摘要"])
        self.assertTrue(行["留证有无"])
        self.assertEqual(行["忽略徽"], "亮")

        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertEqual(核["留证摘要"], 行["留证摘要"])
        self.assertEqual(核["留证号"], r["留证号"])
        self.assertEqual(核["已忽略灯"], "亮")

    def test_忽略成功瞬间廊令快照(self):
        c = self.库()
        r = self.忽略一发(c)
        行 = c.execute("SELECT * FROM 忽略留证表 WHERE 留证号=?", (r["留证号"],)).fetchone()
        import json

        载 = json.loads(行["载荷"])
        self.assertEqual(载["令号"], r["令号"])
        廊 = c.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (载["令号"],)).fetchone()
        self.assertEqual(廊["状态"], "掩码忽略")

    def test_留证时戳单调禁止回拨(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        a = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        忽略留证.揭证(c, 留证号=a["留证号"])
        b = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertNotEqual(a["留证号"], b["留证号"])
        self.assertGreaterEqual(b["留证时"], a["留证时"])
        时刻 = [
            r["时刻"]
            for r in c.execute("SELECT 时刻 FROM 忽略留证表 ORDER BY 编号").fetchall()
        ]
        self.assertEqual(时刻, sorted(时刻))


class 假忽略缺口册(底座):
    """假忽略例「揭留证后再投」：揭后留证空徽灭，再投同票另领收口。"""

    def test_揭留证后留证空徽灭(self):
        c = self.库()
        r = self.忽略一发(c)
        忽略留证.揭证(c, 留证号=r["留证号"])
        证 = 忽略留证.查现场(c, r["留证号"])
        self.assertFalse(证["留证有无"])
        self.assertTrue(证["忽略留证空"])
        self.assertEqual(证["错码"], "忽略留证空")
        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertEqual(核["已忽略灯"], "灭")
        self.assertEqual(核["留证状态"], "已揭")
        验 = 进程信号收尸.校验收尸(c)
        self.assertIn(r["令号"], 验["忽略缺留证"])
        self.assertFalse(验["valid"])

    def test_揭留证后再投同票另领(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        旧 = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        忽略留证.揭证(c, 留证号=旧["留证号"])
        self.assertEqual(忽略信号审计.校核(c, 旧["令号"])["已忽略灯"], "灭")
        新 = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertNotEqual(新["留证号"], 旧["留证号"])
        self.assertFalse(新["留证复用"])
        self.assertEqual(忽略信号审计.校核(c, 新["令号"])["已忽略灯"], "亮")

        验 = 进程信号收尸.校验收尸(c)
        self.assertEqual(验["忽略缺留证"], [])
        self.assertTrue(验["valid"])

    def test_撕证后只验已忽略灯(self):
        c = self.库()
        r = self.忽略一发(c)
        忽略信号审计.撕证(c, r["令号"])
        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertEqual(核["已忽略灯"], "灭")

    def test_揭证幂等与作废只读(self):
        c = self.库()
        r = self.忽略一发(c)
        忽略留证.揭证(c, 留证号=r["留证号"])
        再 = 忽略留证.揭证(c, 留证号=r["留证号"])
        self.assertTrue(再["幂等"])
        忽略信号审计.设掩码(c, "10", "SIGTERM,SIGUSR1")
        行 = c.execute("SELECT 状态 FROM 忽略留证表 WHERE 留证号=?", (r["留证号"],)).fetchone()
        self.assertEqual(行["状态"], "作废")
        with self.assertRaises(忽略留证.留证异常):
            忽略留证.揭证(c, 留证号=r["留证号"])


class 篡改与邻贴(底座):
    def test_手改留证摘要整拒(self):
        c = self.库()
        r = self.忽略一发(c)
        c.execute(
            "UPDATE 忽略留证表 SET 留证摘要='手改摘要' WHERE 留证号=?", (r["留证号"],)
        )
        c.commit()
        证 = 忽略留证.查现场(c)
        self.assertFalse(证["valid"])
        self.assertFalse(证["证明"][0]["摘要对拍"])
        self.assertEqual(忽略信号审计.校核(c, r["令号"])["已忽略灯"], "灭")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGTERM")
        验 = 进程信号收尸.校验收尸(c)
        self.assertIn(r["留证号"], 验["忽略留证篡改"])
        self.assertFalse(验["valid"])

    def test_邻进程留证贴甲时甲忽略徽灭(self):
        c = self.库()
        进程信号收尸.登记进程(c, "11", "乙", "1")
        甲 = self.忽略一发(c, "10")
        乙 = self.忽略一发(c, "11")
        self.assertEqual(忽略信号审计.校核(c, 甲["令号"])["已忽略灯"], "亮")

        c.execute(
            "UPDATE 忽略留证表 SET 留证摘要=? WHERE 留证号=?",
            (乙["留证摘要"], 甲["留证号"]),
        )
        c.commit()

        self.assertEqual(忽略信号审计.校核(c, 甲["令号"])["已忽略灯"], "灭")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGTERM")

        self.assertEqual(忽略信号审计.校核(c, 乙["令号"])["已忽略灯"], "亮")
        乙再 = 进程信号收尸.投递信号(c, "11", "SIGTERM")
        self.assertTrue(乙再["留证复用"])

    def test_留证号禁邻进程粘贴(self):
        c = self.库()
        进程信号收尸.登记进程(c, "11", "乙", "1")
        甲 = self.忽略一发(c, "10")
        乙 = self.忽略一发(c, "11")

        c.execute(
            "INSERT INTO 忽略留证表(进程号,信号号,留证摘要,留证号,状态,时刻,载荷) "
            "VALUES('10',?,?,?,'有效',?, '{}')",
            (乙["信号号"], 乙["留证摘要"], 乙["留证号"], 乙["留证时"]),
        )
        c.commit()
        证 = 忽略留证.查现场(c)
        self.assertFalse(证["valid"])
        self.assertTrue(any(not r["重号对拍"] for r in 证["证明"]))
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGTERM")


class 半截与对撞(底座):
    def test_留证半截整笔回滚(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        一 = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        水位后 = 忽略信号审计.取水位(c, "10")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGTERM", _掐点="留证半截")

        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 信号廊").fetchone()["n"], 1)
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 忽略审计").fetchone()["n"], 1)
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 忽略留证表").fetchone()["n"], 1)

        self.assertEqual(忽略信号审计.取水位(c, "10"), 水位后)

        self.assertEqual(忽略信号审计.校核(c, 一["令号"])["已忽略灯"], "亮")
        self.assertTrue(进程信号收尸.校验收尸(c)["valid"])

    def test_再投对撞双线程(self):
        忽略信号审计.设掩码(self.库(), "10", "SIGTERM")
        果 = []
        错 = []

        def 投():
            c = 连接()
            try:
                果.append(进程信号收尸.投递信号(c, "10", "SIGTERM"))
            except Exception as e:
                错.append(e)
            finally:
                c.close()

        线程 = [threading.Thread(target=投) for _ in range(2)]
        for t in 线程:
            t.start()
        for t in 线程:
            t.join()
        self.assertGreaterEqual(len(果), 1)
        c = self.库()
        廊数 = c.execute("SELECT COUNT(*) n FROM 信号廊").fetchone()["n"]
        self.assertEqual(廊数, len(果))
        self.assertEqual(忽略信号审计.取水位(c, "10"), len(果))

        self.assertEqual(忽略留证.忽略缺留证(c), [])
        self.assertEqual(忽略留证.留证篡改(c), [])
        证数 = c.execute("SELECT COUNT(*) n FROM 忽略留证表").fetchone()["n"]
        self.assertGreaterEqual(证数, 1)
        self.assertTrue(进程信号收尸.校验收尸(c)["valid"])


class 改忽略与错码(底座):
    def test_改忽略旧留证作废另领(self):
        c = self.库()
        r = self.忽略一发(c)
        忽略信号审计.设掩码(c, "10", "SIGTERM,SIGUSR1")
        行 = c.execute("SELECT 状态 FROM 忽略留证表 WHERE 留证号=?", (r["留证号"],)).fetchone()
        self.assertEqual(行["状态"], "作废")
        新 = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertNotEqual(新["留证号"], r["留证号"])
        self.assertFalse(新["留证复用"])
        self.assertEqual(忽略信号审计.校核(c, 新["令号"])["已忽略灯"], "亮")

    def test_复用旧号回包锁死留证空(self):
        c = self.库()
        r = self.忽略一发(c)
        忽略信号审计.设掩码(c, "10", "SIGTERM,SIGUSR1")
        证 = 忽略留证.查现场(c, r["留证号"])
        self.assertFalse(证["留证有无"])
        self.assertTrue(证["忽略留证空"])
        self.assertEqual(证["错码"], "忽略留证空")

    def test_错码忽略留证空(self):
        c = self.库()
        with self.assertRaises(忽略信号审计.忽略审计异常):
            忽略信号审计.设掩码(c, "10", "SIGBOGUS")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGBOGUS")
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 忽略留证表").fetchone()["n"], 0)
        证 = 忽略留证.查现场(c)
        self.assertFalse(证["留证有无"])
        self.assertTrue(证["忽略留证空"])
        self.assertEqual(证["错码"], "忽略留证空")

        self.assertNotIn(证["错码"], 忽略留证.错码分家)

    def test_改忽略与再投交错失败闭(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        忽略信号审计.开窗(c, "10")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 忽略留证表").fetchone()["n"], 0)
        忽略信号审计.关窗(c, "10", "SIGTERM")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(r["状态"], "掩码忽略")
        self.assertTrue(r["留证号"].startswith("忽留-"))


class 夹具册(底座):
    def test_忽略留证册通过(self):
        c = self.库()
        r = 夹具卡匣.跑忽略留证册(c)
        self.assertEqual(r["例"], "忽略后再投")
        self.assertTrue(r["valid"], r)

    def test_假忽略缺口册通过(self):
        c = self.库()
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "10", "worker", "1")
        r = 夹具卡匣.跑假忽略缺口册(c)
        self.assertEqual(r["例"], "揭留证后再投")
        self.assertTrue(r["valid"], r)

    def test_分册不混写(self):
        真 = 夹具卡匣.读匣(夹具卡匣.忽略留证册)
        假 = 夹具卡匣.读匣(夹具卡匣.假忽略缺口册)
        self.assertEqual(真["例"], "忽略后再投")
        self.assertEqual(假["例"], "揭留证后再投")
        self.assertNotEqual(真["匣"], 假["匣"])
        self.assertNotEqual(真["步骤"], 假["步骤"])


class 收尸验联动(底座):
    def test_缺留证进差异区(self):
        c = self.库()
        r = self.忽略一发(c)
        忽略留证.揭证(c, 留证号=r["留证号"])
        验 = 进程信号收尸.校验收尸(c)
        self.assertIn(r["令号"], 验["忽略缺留证"])
        self.assertIn(r["令号"], 验["差异区"]["忽略缺留证"])
        self.assertFalse(验["valid"])

    def test_篡改进差异区(self):
        c = self.库()
        r = self.忽略一发(c)
        c.execute("UPDATE 忽略留证表 SET 留证摘要='x' WHERE 留证号=?", (r["留证号"],))
        c.commit()
        验 = 进程信号收尸.校验收尸(c)
        self.assertIn(r["留证号"], 验["忽略留证篡改"])
        self.assertFalse(验["valid"])

    def test_真忽略收尸验无差异(self):
        c = self.库()
        self.忽略一发(c)
        验 = 进程信号收尸.校验收尸(c)
        self.assertTrue(验["valid"])
        self.assertEqual(验["忽略缺留证"], [])
        self.assertEqual(验["忽略留证篡改"], [])


if __name__ == "__main__":
    unittest.main()
