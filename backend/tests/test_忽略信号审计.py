import os
import tempfile
import unittest
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-ignore-test-")
os.environ.setdefault(
    "预置目录", str(Path(__file__).resolve().parent.parent.parent / "fixtures")
)

from app import seed
from app.db import 连接
from app.modules import 忽略信号审计, 进程信号收尸, 夹具卡匣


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


class 忽略同笔匣(底座):
    """正例册：掩码忽略后再投，已忽略须能核到证据。"""

    def test_掩码忽略后再投有证(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(r["状态"], "掩码忽略")
        self.assertTrue(r["有证"])
        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertTrue(核["有证"])
        self.assertEqual(核["审计灯"], "绿")
        self.assertEqual(核["已忽略灯"], "亮")
        self.assertTrue(核["快照对拍"])
        self.assertEqual(核["掩码快照"], 忽略信号审计.位图("SIGTERM"))

    def test_快照十六进制与掩码对拍(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM,SIGUSR1")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        a = c.execute("SELECT * FROM 忽略审计 WHERE 令号=?", (r["令号"],)).fetchone()
        self.assertRegex(a["掩码快照"], r"^[0-9A-F]{8}$")
        self.assertEqual(a["掩码快照"], 忽略信号审计.位图(a["掩码原文"]))
        
        期望 = (1 << 14) | (1 << 9)
        self.assertEqual(int(a["掩码快照"], 16), 期望)

    def test_忽略不计退出(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"], 0)
        p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号='10'").fetchone()
        self.assertEqual(p["态"], "运行")
        self.assertEqual(忽略信号审计.忽略误记退出(c), [])

    def test_邻令证据不串(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        a = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        b = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertNotEqual(a["令号"], b["令号"])
        核a = 忽略信号审计.校核(c, a["令号"])
        核b = 忽略信号审计.校核(c, b["令号"])
        self.assertEqual(核a["令号"], a["令号"])
        self.assertEqual(核b["令号"], b["令号"])
        
        忽略信号审计.撕证(c, a["令号"])
        self.assertEqual(忽略信号审计.校核(c, b["令号"])["已忽略灯"], "亮")
        self.assertEqual(忽略信号审计.校核(c, a["令号"])["已忽略灯"], "灭")


class 廊读缺口匣(底座):
    """负例册：撕证后再挂按选定臂整拒；廊读缺口须钉并灭灯。"""

    def test_无证廊行已忽略灯灭(self):
        c = self.库()
        r = 忽略信号审计.伪造忽略廊行(c, "10", "SIGTERM")
        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertFalse(核["有证"])
        self.assertEqual(核["忽略态"], "缺证")
        self.assertEqual(核["审计灯"], "红")
        self.assertEqual(核["已忽略灯"], "灭")
        self.assertFalse(核["valid"])

    def test_撕证后再挂整拒且灭灯(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        忽略信号审计.撕证(c, r["令号"])
        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertEqual(核["忽略态"], "已撕")
        self.assertEqual(核["已忽略灯"], "灭")
        with self.assertRaises(忽略信号审计.忽略审计异常):
            忽略信号审计.重挂忽略(c, r["令号"])
        
        self.assertEqual(忽略信号审计.校核(c, r["令号"])["已忽略灯"], "灭")

    def test_撕证后再投是否亮忽略_拆开验(self):
        """撕证后再投：新令仍能凭同笔证据亮已忽略；旧令保持灭灯。"""
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        旧 = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        忽略信号审计.撕证(c, 旧["令号"])
        新 = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(忽略信号审计.校核(c, 旧["令号"])["已忽略灯"], "灭")
        self.assertEqual(忽略信号审计.校核(c, 新["令号"])["已忽略灯"], "亮")

    def test_去忽略后再投直达(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        进程信号收尸.投递信号(c, "10", "SIGTERM")
        忽略信号审计.设掩码(c, "10", "")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(r["状态"], "已投递")
        self.assertFalse(r["有证"])
        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertEqual(核["已忽略灯"], "灭")


class 穿透册(底座):
    """可忽略与不可忽略两套对照。"""

    def test_不可忽略穿透(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGKILL,SIGSTOP")
        for 信号 in ("SIGKILL", "SIGSTOP"):
            r = 进程信号收尸.投递信号(c, "10", 信号)
            self.assertEqual(r["状态"], "已投递", 信号)
            self.assertFalse(r["有证"])
            核 = 忽略信号审计.校核(c, r["令号"])
            self.assertEqual(核["已忽略灯"], "灭")

    def test_可忽略对照仍忽略(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(r["状态"], "掩码忽略")
        self.assertTrue(r["有证"])


class 投递硬约束(底座):
    def test_热改窗口投递失败闭(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        忽略信号审计.开窗(c, "10")
        水位前 = 忽略信号审计.取水位(c, "10")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGTERM")
        
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 信号廊").fetchone()["n"], 0)
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 忽略审计").fetchone()["n"], 0)
        self.assertEqual(忽略信号审计.取水位(c, "10"), 水位前)
        
        忽略信号审计.关窗(c, "10")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        self.assertEqual(r["状态"], "掩码忽略")

    def test_半截投递整笔回滚(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        水位前 = 忽略信号审计.取水位(c, "10")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.投递信号(c, "10", "SIGTERM", _掐点="忽略半截")
        
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 信号廊").fetchone()["n"], 0)
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 忽略审计").fetchone()["n"], 0)
        self.assertEqual(忽略信号审计.取水位(c, "10"), 水位前)

    def test_错码忽略无痕(self):
        c = self.库()
        with self.assertRaises(忽略信号审计.忽略审计异常):
            忽略信号审计.设掩码(c, "10", "SIGBOGUS")
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 忽略审计").fetchone()["n"], 0)


class 世代审计(底座):
    def test_升世代后旧审计只读(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        世代旧 = 忽略信号审计.取世代(c, "10")
        
        忽略信号审计.设掩码(c, "10", "SIGTERM,SIGUSR1")
        self.assertGreater(忽略信号审计.取世代(c, "10"), 世代旧)
        核 = 忽略信号审计.校核(c, r["令号"])
        self.assertTrue(核["旧世代"])
        self.assertTrue(核["只读"])
        with self.assertRaises(忽略信号审计.忽略审计异常):
            忽略信号审计.撕证(c, r["令号"])
        with self.assertRaises(忽略信号审计.忽略审计异常):
            忽略信号审计.重挂忽略(c, r["令号"])

    def test_世代与总表同源(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        r = 进程信号收尸.投递信号(c, "10", "SIGTERM")
        总 = 忽略信号审计.审计总表(c)
        hit = [x for x in 总 if x["令号"] == r["令号"]][0]
        self.assertEqual(hit["世代"], 忽略信号审计.取世代(c, "10"))
        self.assertTrue(hit["自洽"])


class 收尸验差异区(底座):
    def test_忽略证据可核不影响收尸验(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        进程信号收尸.投递信号(c, "10", "SIGTERM")
        v = 进程信号收尸.校验收尸(c)
        self.assertTrue(v["valid"])
        self.assertEqual(v["忽略缺证"], [])
        self.assertEqual(v["忽略误记退出"], [])

    def test_伪廊行计入缺证(self):
        c = self.库()
        忽略信号审计.伪造忽略廊行(c, "10", "SIGTERM")
        v = 进程信号收尸.校验收尸(c)
        self.assertFalse(v["valid"])
        self.assertEqual(len(v["忽略缺证"]), 1)

    def test_忽略误记退出被抓(self):
        c = self.库()
        忽略信号审计.设掩码(c, "10", "SIGTERM")
        进程信号收尸.投递信号(c, "10", "SIGTERM")
        
        c.execute(
            "INSERT INTO 退出账(账号,进程号,退出码,退出时,说明) VALUES('EX-FAKE','10',0,?, '误将忽略记成退出')",
            (进程信号收尸.现在(),),
        )
        c.commit()
        v = 进程信号收尸.校验收尸(c)
        self.assertFalse(v["valid"])
        self.assertTrue(v["忽略误记退出"])


class 夹具匣验(底座):
    def test_忽略同笔匣通过(self):
        c = self.库()
        r = 夹具卡匣.跑忽略同笔匣(c)
        self.assertTrue(r["valid"], r)

    def test_廊读缺口匣通过(self):
        c = self.库()
        进程信号收尸.演示复位(c)
        r = 夹具卡匣.跑廊读缺口匣(c)
        self.assertTrue(r["valid"], r)

    def test_穿透对照通过(self):
        c = self.库()
        r = 夹具卡匣.跑穿透对照(c)
        self.assertTrue(r["valid"], r)


if __name__ == "__main__":
    unittest.main()
