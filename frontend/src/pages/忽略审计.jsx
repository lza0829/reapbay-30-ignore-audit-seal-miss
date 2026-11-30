import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 忽略审计() {
  const [总, set总] = useState(null);
  const [核, set核] = useState(null);
  const [匣, set匣] = useState({});
  const [令号, set令号] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const reload = () =>
    取("/忽略审计/总表")
      .then(set总)
      .catch((e) => setErr(String(e.message || e)));

  const 跑匣 = async (名) => {
    setErr("");
    try {
      const r = await 取("/夹具/" + encodeURIComponent(名));
      set匣((旧) => ({ ...旧, [名]: r }));
    } catch (e) {
      setErr(String(e.message || e));
    }
  };

  useEffect(() => {
    reload();
  }, []);

  const 核单 = async () => {
    if (!令号.trim()) return;
    set核(await 取("/忽略审计/核?令号=" + encodeURIComponent(令号.trim())));
  };
  const 动作 = async (fn, arg) => {
    setErr("");
    setMsg("");
    try {
      const r = await fn(arg);
      setMsg(JSON.stringify(r));
      await reload();
      if (核?.令号 === arg) await 核单();
    } catch (e) {
      setErr(String(e.message || e));
      await reload();
    }
  };

  const 汇总 = 总?.汇总;
  const 审计行 = 总?.审计 || [];
  const 世代行 = 总?.世代 || [];
  const 窗口行 = 总?.窗口 || [];
  const 水位行 = 总?.水位 || [];

  return (
    <div>
      <h1 className="题">忽略审计</h1>
      <p className="述">
        口径：忽略同笔臂 —— 忽略证据与投递同一事务成败；廊行只单向引用证据，无证不得亮「已忽略」。
        旧世代审计只读；掩码位图只读，不在本页手改。
      </p>
      {err && <pre className="码">{err}</pre>}
      {msg && <pre className="码">{msg}</pre>}

      <div className="行">
        <button className="次" onClick={reload}>刷新审计</button>
        <button className="次" onClick={() => 跑匣("忽略同笔匣")}>跑忽略同笔匣</button>
        <button className="次" onClick={() => 跑匣("廊读缺口匣")}>跑廊读缺口匣</button>
        <button className="次" onClick={() => 跑匣("穿透对照")}>跑穿透对照</button>
      </div>

      {(匣["忽略同笔匣"] || 匣["廊读缺口匣"] || 匣["穿透对照"]) && (
        <>
          <h2 className="节题">夹具分匣结果（禁混写）</h2>
          {["忽略同笔匣", "廊读缺口匣", "穿透对照"].map((名) =>
            匣[名] ? (
              <Table
                key={名}
                columns={[
                  { key: "匣", title: "匣" },
                  {
                    key: "valid",
                    title: "结论",
                    className: (r) => (r.valid ? "通" : "拒"),
                    render: (r) => (r.valid ? "通" : "拒"),
                  },
                  { key: "不许混写", title: "明细", render: (r) => JSON.stringify(r) },
                ]}
                rows={[{ ...匣[名], 匣: 名 }]}
              />
            ) : null
          )}
        </>
      )}

      {汇总 && (
        <div className="格">
          {Object.entries(汇总).map(([k, v]) => (
            <div className="格项" key={k}>
              <b>{String(v)}</b>
              <span>{k}</span>
            </div>
          ))}
        </div>
      )}

      <h2 className="节题">按令号核证</h2>
      <div className="行">
        <input value={令号} onChange={(e) => set令号(e.target.value)} placeholder="令号 SIG-..." />
        <button className="主钮" onClick={核单}>核对</button>
      </div>
      {核 && (
        <Table
          columns={[
            { key: "项", title: "项" },
            {
              key: "值",
              title: "值",
              className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : ""),
            },
          ]}
          rows={Object.entries(核).map(([k, v]) => ({
            项: k,
            值: typeof v === "object" ? JSON.stringify(v) : String(v),
          }))}
          empty="尚未核对"
        />
      )}

      <h2 className="节题">忽略审计总表（证据一侧）</h2>
      <Table
        columns={[
          { key: "令号", title: "令号" },
          { key: "目标进程号", title: "目标进程号" },
          { key: "信号名", title: "信号名" },
          { key: "掩码原文", title: "掩码原文" },
          { key: "掩码快照", title: "快照(hex)" },
          { key: "掩码摘要", title: "掩码摘要", render: (r) => r.掩码摘要.slice(0, 12) + "…" },
          { key: "核对位", title: "核对位" },
          { key: "世代", title: "世代" },
          { key: "证据状态", title: "证据状态" },
          {
            key: "自洽",
            title: "快照对拍",
            className: (r) => (r.快照对拍 ? "通" : "拒"),
            render: (r) => (r.快照对拍 ? "对拍" : "错拍"),
          },
          {
            key: "操作",
            title: "操作",
            render: (r) => (
              <span className="行">
                <button className="次" onClick={() => 动作((x) => 递("/忽略审计/撕证", { 令号: x }), r.令号)}>
                  撕证
                </button>
                <button className="次" onClick={() => 动作((x) => 递("/忽略审计/重挂", { 令号: x }), r.令号)}>
                  重挂
                </button>
              </span>
            ),
          },
        ]}
        rows={审计行}
      />

      <h2 className="节题">掩码世代（旧世代只读）</h2>
      <Table
        columns={[
          { key: "进程号", title: "进程号" },
          { key: "世代", title: "世代" },
          { key: "累计改", title: "累计改" },
          { key: "更新时", title: "更新时" },
        ]}
        rows={世代行}
        empty="无世代记录"
      />

      <h2 className="节题">热改窗口 / 投递水位</h2>
      <Table
        columns={[
          { key: "进程号", title: "进程号" },
          { key: "信号掩码", title: "窗口内掩码" },
          { key: "开启时", title: "开启时" },
        ]}
        rows={窗口行}
        empty="窗口全关"
      />
      <Table
        columns={[
          { key: "进程号", title: "进程号" },
          { key: "水位", title: "投递水位" },
          { key: "更新时", title: "更新时" },
        ]}
        rows={水位行}
        empty="无水位"
      />
    </div>
  );
}
