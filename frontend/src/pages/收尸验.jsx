import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 收尸验() {
  const [v, setV] = useState(null);
  const [err, setErr] = useState("");
  const reload = () => 取("/收尸验").then(setV).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 摘要 = v
    ? [
        { 项: "valid", 值: String(v.valid) },
        { 项: "口径", 值: v.口径 },
        { 项: "僵尸数", 值: v.僵尸数 },
        { 项: "待收数", 值: v.待收数 },
      ]
    : [];
  const 幽灵 = (v?.幽灵僵尸无队 || []).map((x) => ({ 进程号: x }));
  const 多队 = (v?.队列无对应僵尸 || []).map((x) => ({ 进程号: x }));
  const 缺证 = (v?.忽略缺证 || []).map((x) => ({ 令号: x }));
  const 误记 = (v?.忽略误记退出 || []).map((x) => ({ 差异: x }));
  const 缺留证 = (v?.忽略缺留证 || []).map((x) => ({ 令号: x }));
  const 留证篡改 = (v?.忽略留证篡改 || []).map((x) => ({ 留证号: x }));
  return (
    <div>
      <h1 className="题">收尸验</h1>
      <p className="述">核对僵尸态与收割队列同票，并核对忽略证据与忽略留证：忽略缺证 / 忽略缺留证 / 留证篡改 / 忽略误记退出 → valid=false。忽略不计退出。</p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <h2 className="节题">校验摘要</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : ""),
          },
        ]}
        rows={摘要}
        empty="尚未校验"
      />
      <h2 className="节题">幽灵僵尸无队</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={幽灵} empty="无" />
      <h2 className="节题">队列无对应僵尸</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={多队} empty="无" />
      <h2 className="节题">忽略缺证（差异区）</h2>
      <Table columns={[{ key: "令号", title: "令号" }]} rows={缺证} empty="无" />
      <h2 className="节题">忽略缺留证（差异区）</h2>
      <Table columns={[{ key: "令号", title: "令号" }]} rows={缺留证} empty="无" />
      <h2 className="节题">忽略留证篡改（差异区）</h2>
      <Table columns={[{ key: "留证号", title: "留证号" }]} rows={留证篡改} empty="无" />
      <h2 className="节题">忽略误记退出（差异区）</h2>
      <Table columns={[{ key: "差异", title: "差异" }]} rows={误记} empty="无" />
    </div>
  );
}
