import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 页忽略留证() {
  const [data, setData] = useState(null);
  const [匣, set匣] = useState({});
  const [留证号, set留证号] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const reload = () =>
    取("/核证/忽略留证").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { reload(); }, []);

  const 跑匣 = async (名) => {
    setErr("");
    try {
      const r = await 取("/夹具/" + encodeURIComponent(名));
      set匣((旧) => ({ ...旧, [名]: r }));
      await reload();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };

  const 揭 = async () => {
    if (!留证号.trim()) return;
    setErr("");
    setMsg("");
    try {
      setMsg(JSON.stringify(await 递("/忽略留证/揭证", { 留证号: 留证号.trim() })));
    } catch (e) {
      setErr(String(e.message || e));
    }
    await reload();
  };

  const 行 = data?.证明 || [];
  const 汇总 = data?.汇总;
  const 空 = data ? data.忽略留证空 : null;
  const 灯 = (v) => (v === "亮" ? "忽亮" : "忽灭");
  const 审灯 = (v) => (v === "绿" ? "审绿" : v === "红" ? "审红" : "");

  return (
    <div>
      <h1 className="题">忽略留证核证</h1>
      <p className="述">
        口径：同票忽略留证 —— 忽略成功同票落留证（进程号、信号号、留证摘要、留证时），
        同信号再投先读留证；无留证不得假忽略并维持忽略绿。留证摘要取信号号|进程号竖线串，
        禁止用徽色代替；留证号前缀「忽留」，时戳单调禁止回拨。改忽略后旧留证作废另领。
      </p>
      {err && <pre className="码">{err}</pre>}
      {msg && <pre className="码">{msg}</pre>}

      <div className="行">
        <button className="次" onClick={reload}>刷新</button>
        <button className="次" onClick={() => 跑匣("忽略留证册")}>跑真忽略册（忽略后再投）</button>
        <button className="次" onClick={() => 跑匣("假忽略缺口册")}>跑假忽略册（揭留证后再投）</button>
        <input value={留证号} onChange={(e) => set留证号(e.target.value)} placeholder="留证号 忽留-..." />
        <button className="次" onClick={揭}>揭留证</button>
      </div>

      {data && (
        <div className="格">
          <div className="格项">
            <b className={空 ? "拒" : "通"}>{空 ? "忽略留证空" : "留证有"}</b>
            <span>页角留证徽（与留证有无同向）</span>
          </div>
          <div className="格项"><b>{data.留证有无 ? "有" : "无"}</b><span>留证有无</span></div>
          <div className="格项"><b>{data.valid ? "通" : "拒"}</b><span>核证 valid</span></div>
          <div className="格项"><b>{data.错码 || "无"}</b><span>错码（与转储/继承分家）</span></div>
          {汇总 && Object.entries(汇总).map(([k, v]) => (
            <div className="格项" key={k}><b>{String(v)}</b><span>{k}</span></div>
          ))}
        </div>
      )}

      {(匣["忽略留证册"] || 匣["假忽略缺口册"]) && (
        <>
          <h2 className="节题">分册夹具结果（两册分装，禁串种子）</h2>
          {["忽略留证册", "假忽略缺口册"].map((名) =>
            匣[名] ? (
              <Table
                key={名}
                columns={[
                  { key: "匣", title: "册" },
                  { key: "例", title: "例名" },
                  {
                    key: "valid",
                    title: "结论",
                    className: (r) => (r.valid ? "通" : "拒"),
                    render: (r) => (r.valid ? "通" : "拒"),
                  },
                  { key: "明细", title: "明细", render: (r) => JSON.stringify(r) },
                ]}
                rows={[{ ...匣[名], 匣: 名, 明细: "" }]}
              />
            ) : null
          )}
        </>
      )}

      <h2 className="节题">留证册（摘要列与核证同源，审计灯 / 忽略徽分列）</h2>
      <Table
        columns={[
          { key: "留证号", title: "留证号" },
          { key: "进程号", title: "进程号" },
          { key: "信号号", title: "信号号" },
          { key: "信号名", title: "信号名" },
          { key: "竖线串", title: "竖线串(信号号|进程号)" },
          {
            key: "留证摘要",
            title: "留证摘要(sha256)",
            render: (r) => (r.留证摘要 ? r.留证摘要.slice(0, 12) + "…" : "—"),
          },
          { key: "留证时", title: "留证时(单调)" },
          { key: "状态", title: "状态" },
          { key: "令号", title: "廊令", render: (r) => r.令号 || "—" },
          {
            key: "廊令有无",
            title: "廊令有无",
            className: (r) => (r.廊令有无 ? "通" : "拒"),
            render: (r) => (r.廊令有无 ? "有" : "无"),
          },
          {
            key: "留证有无",
            title: "留证有无",
            className: (r) => (r.留证有无 ? "通" : "拒"),
            render: (r) => (r.留证有无 ? "有" : "无"),
          },
          {
            key: "审计灯",
            title: "审计灯",
            className: (r) => 审灯(r.审计灯),
            render: (r) => (r.审计灯 === "绿" ? "● 绿" : r.审计灯 === "红" ? "● 红" : "—"),
          },
          {
            key: "忽略徽",
            title: "忽略徽",
            className: (r) => 灯(r.忽略徽),
            render: (r) => (r.忽略徽 === "亮" ? "◆ 亮" : "◇ 灭"),
          },
          {
            key: "核对记",
            title: "核对记",
            render: (r) => (r.核对记 || []).join(" "),
          },
        ]}
        rows={行}
        empty="忽略留证空"
      />

      <h2 className="节题">核对记（与留证空同屏）</h2>
      <pre className="码">{(data?.核对记 || []).join("\n") || "（无留证，无核对记）"}</pre>
    </div>
  );
}
