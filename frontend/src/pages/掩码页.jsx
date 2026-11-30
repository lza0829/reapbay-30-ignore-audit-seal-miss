import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 掩码页() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");
  const reload = () =>
    取("/忽略审计/掩码总表").then(setRows).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  return (
    <div>
      <h1 className="题">掩码页 · 只读</h1>
      <p className="述">
        掩码位图由服务端派生，本页只读，禁止手改。掩码变更走信号廊（设掩码 / 开窗 / 关窗），
        每次有效变更升一代；旧世代审计随之只读。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <Table
        columns={[
          { key: "进程号", title: "进程号" },
          { key: "名", title: "名" },
          { key: "信号掩码", title: "掩码原文", render: (r) => r.信号掩码 || "∅" },
          { key: "掩码位图", title: "位图(hex，只读)" },
          { key: "世代", title: "世代" },
          { key: "累计改", title: "累计改" },
          { key: "窗口", title: "热改窗口", className: (r) => (r.窗口 === "开" ? "僵" : "") },
          { key: "有效证", title: "有效忽略证" },
          { key: "只读", title: "写权", render: (r) => (r.只读 ? "只读" : "—") },
        ]}
        rows={rows}
      />
    </div>
  );
}
