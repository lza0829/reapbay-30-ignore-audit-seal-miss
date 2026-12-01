import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 信号廊() {
  const [rows, setRows] = useState([]);
  const [pid, setPid] = useState("10");
  const [掩码, set掩码] = useState("SIGTERM");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const reload = () =>
    取("/忽略审计/廊").then(setRows).catch((e) => setErr(String(e.message || e)));

  useEffect(() => {
    reload();
  }, []);

  const 做 = async (fn) => {
    setErr("");
    setMsg("");
    try {
      setMsg(JSON.stringify(await fn()));
    } catch (e) {
      setErr(String(e.message || e));
    }
    await reload();
  };

  const 灯 = (v) => (v === "亮" ? "忽亮" : "忽灭");
  const 审灯 = (v) => (v === "绿" ? "审绿" : v === "红" ? "审红" : "");

  return (
    <div>
      <h1 className="题">信号廊</h1>
      <p className="述">
        向运行中进程投递信号。命中掩码且信号可忽略 → 记「掩码忽略」并与忽略证据、忽略留证同笔；
        同信号再投先读留证，无证不得亮已忽略。SIGKILL / SIGSTOP 即使命中掩码也穿透。
      </p>
      {err && <pre className="码">{err}</pre>}
      {msg && <pre className="码">{msg}</pre>}

      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="目标进程号" />
        <button
          className="主钮"
          onClick={() => 做(() => 递("/信号廊/投递", { 目标进程号: pid, 信号名: "SIGTERM" }))}
        >
          投递 SIGTERM
        </button>
        <button
          className="次"
          onClick={() => 做(() => 递("/信号廊/投递", { 目标进程号: pid, 信号名: "SIGKILL" }))}
        >
          投递 SIGKILL（穿透）
        </button>
        <input value={掩码} onChange={(e) => set掩码(e.target.value)} placeholder="掩码，逗号分隔" />
        <button
          className="次"
          onClick={() => 做(() => 递("/进程树/掩码", { 进程号: pid, 信号掩码: 掩码 }))}
        >
          设掩码
        </button>
        <button className="次" onClick={() => 做(() => 递("/进程树/掩码/开窗", { 进程号: pid }))}>
          开热改窗
        </button>
        <button
          className="次"
          onClick={() => 做(() => 递("/进程树/掩码/关窗", { 进程号: pid, 信号掩码: 掩码 }))}
        >
          关窗并落掩码
        </button>
        <button className="次" onClick={reload}>刷新</button>
      </div>

      <Table
        columns={[
          { key: "令号", title: "令号" },
          { key: "目标进程号", title: "目标进程号" },
          { key: "信号名", title: "信号名" },
          { key: "状态", title: "状态" },
          { key: "忽略态", title: "忽略态" },
          { key: "有证", title: "有证", render: (r) => (r.有证 ? "有" : "无") },
          { key: "掩码快照", title: "快照(hex)", render: (r) => r.掩码快照 || "—" },
          { key: "留证号", title: "留证号", render: (r) => r.留证号 || "—" },
          {
            key: "留证有无",
            title: "留证",
            className: (r) => (r.状态 === "掩码忽略" ? (r.留证有无 ? "通" : "拒") : ""),
            render: (r) => (r.状态 === "掩码忽略" ? (r.留证有无 ? "有" : "无") : "—"),
          },
          { key: "窗口", title: "窗口" },
          { key: "水位", title: "水位" },
          {
            key: "审计灯",
            title: "审计灯",
            className: (r) => 审灯(r.审计灯),
            render: (r) => (r.审计灯 === "绿" ? "● 绿" : r.审计灯 === "红" ? "● 红" : "—"),
          },
          {
            key: "已忽略灯",
            title: "已忽略灯",
            className: (r) => 灯(r.已忽略灯),
            render: (r) => (r.已忽略灯 === "亮" ? "◆ 亮" : "◇ 灭"),
          },
          { key: "投递时", title: "投递时" },
        ]}
        rows={rows}
      />
    </div>
  );
}
