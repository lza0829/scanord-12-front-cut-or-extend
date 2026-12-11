import React, { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";

// 前肩归类切换后广播的全局事件：所有观测页据此重新取数，保证全仓同一种口径。
const FRONT_MODE_EVENT = "scanord:front-mode-changed";

async function api(path, opts) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.summary || data.detail || res.statusText);
  return data;
}

// 右侧索引：避开纹深左栏 / 热格顶栏步骤条句式
const NAV = [
  ["/", "时序总册"],
  ["/hline", "行距刻度"],
  ["/vline", "场距刻度"],
  ["/sync", "同步脉宽"],
  ["/porch", "消隐肩宽"],
  ["/window", "有效窗格"],
  ["/coords", "坐标校尺"],
  ["/synth", "综合净室"],
  ["/dual", "双册对读"],
  ["/neighbor", "邻签禁串"],
  ["/suite", "通关总页"],
  ["/guide", "使用须知"],
];

// 逐拍有效窗格：每个拍位一格；前肩格在 cut 下熄灭（虚线暗格），extend 下橙色点亮。
function BeatGrid({ grid }) {
  if (!grid || !Array.isArray(grid.cells) || !grid.cells.length) return null;
  const groupOrder = ["sync", "back", "active", "front"];
  const groups = groupOrder
    .map((seg) => {
      const cells = grid.cells.filter((c) => c.seg === seg);
      if (!cells.length) return null;
      const beats = cells.map((c) => c.beat);
      return {
        seg,
        cells,
        width: cells.length,
        range: `${Math.min(...beats)}–${Math.max(...beats)}`,
        label: cells[0].segment,
      };
    })
    .filter(Boolean);
  const totals = grid.totals || {};
  return (
    <div className={`beatgrid mode-${grid.mode || "cut"}`}>
      <div className="beatgrid-head">
        <span className="beatgrid-title">
          逐拍有效窗格 · {grid.scenario || "wide_porch"}（行向 {grid.axis || "h"}）
        </span>
        <span className="beatgrid-total">
          当前「{grid.mode_label}」有效 <b>{totals.current}</b> 拍
          <em>即灭 {totals.cut} · 仍算有效 {totals.extend}</em>
        </span>
      </div>
      <div className="beat-track">
        {groups.map((g) => (
          <div className={`beat-seg beat-seg-${g.seg}`} key={g.seg}>
            <div className="beat-seg-label">
              <b>{g.label}</b>
              <span>
                {g.width} 拍 · 拍位 {g.range}
                {g.seg === "back" ? ` · 窗口起点@${grid.window_start}` : ""}
                {g.seg === "front"
                  ? grid.mode === "extend"
                    ? " · 前肩保持点亮并计入"
                    : " · 前肩置无效、不计入"
                  : ""}
              </span>
            </div>
            <div className="beat-cells">
              {g.cells.map((c) => (
                <span
                  key={c.beat}
                  className={`beat-cell seg-${c.seg} ${c.lit ? "is-lit" : "is-off"}`}
                  title={`拍 ${c.beat}｜${c.segment}｜${c.state}`}
                >
                  <i className="beat-marker" aria-hidden="true" />
                  <em>{c.beat}</em>
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
      <ul className="beat-legend">
        {(grid.legend || []).map((l) => (
          <li key={l.seg}>
            <i className={`legend-swatch seg-${l.seg}`} aria-hidden="true" />
            {l.label}
          </li>
        ))}
      </ul>
    </div>
  );
}

// 全局前肩归类开关：GET 状态、POST 切换并持久化，成功后广播事件让各页跟随。
function FrontSwitch() {
  const [state, setState] = useState(null);
  const [busyMode, setBusyMode] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try {
      const d = await api("/api/front-class");
      setState(d);
      setErr("");
    } catch (e) {
      setErr(String(e.message || e));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const choose = useCallback(
    async (mode) => {
      if (busyMode || mode === state?.mode) return;
      setBusyMode(mode);
      setErr("");
      try {
        const d = await api("/api/front-class", {
          method: "POST",
          body: JSON.stringify({ mode }),
        });
        setState(d);
        window.dispatchEvent(
          new CustomEvent(FRONT_MODE_EVENT, { detail: { mode: d.mode, payload: d } })
        );
      } catch (e) {
        setErr(String(e.message || e));
      } finally {
        setBusyMode("");
      }
    },
    [busyMode, state?.mode]
  );

  const matrix = state?.matrix;
  const longModes = matrix?.long?.modes;
  const zeroModes = matrix?.zero?.modes;
  const curLong = state?.mode && longModes ? longModes[state.mode]?.h_effective_beats : null;

  return (
    <div className="front-bar" role="region" aria-label="前肩归类全局切换">
      <div className="front-bar-id">
        <span className="front-bar-title">前肩归类</span>
        <span className="front-bar-path" title="冷启动后仍读取此持久化文件">
          唯一口径 · {state?.selection_path || "policies/front_class.selection"}
        </span>
      </div>
      <div className="front-switch" role="group" aria-label="前肩归类两面">
        {(state?.options || [
          { mode: "cut", label: "即灭", rtl_mode_cut: 1, rule: "前肩段内有效标记置无效" },
          { mode: "extend", label: "仍算有效", rtl_mode_cut: 0, rule: "前肩段内有效标记保持有效" },
        ]).map((o) => {
          const active = state?.mode === o.mode;
          return (
            <button
              key={o.mode}
              type="button"
              className={`face face-${o.mode}${active ? " on" : ""}`}
              aria-pressed={active}
              disabled={!!busyMode}
              title={o.rule}
              onClick={() => choose(o.mode)}
            >
              <span className="face-label">{o.label}</span>
              <span className="face-token">
                {o.mode} · mode_cut={o.rtl_mode_cut}
                {busyMode === o.mode ? " · 保存中…" : active ? " · 当前" : ""}
              </span>
            </button>
          );
        })}
      </div>
      <div className="front-bar-nums">
        {longModes && zeroModes ? (
          <>
            <span className="fb-num">
              wide_porch 有效拍 <b className="n-cut">{longModes.cut.h_effective_beats}</b>
              <i>↔</i>
              <b className="n-ext">{longModes.extend.h_effective_beats}</b>
              <em>（差一整段前肩 {matrix.long.h_front}）</em>
              {curLong != null && <em className="n-current">当前 {curLong}</em>}
            </span>
            <span className="fb-num">
              front_zero <b>{zeroModes.cut.h_effective_beats}</b>＝
              <b>{zeroModes.extend.h_effective_beats}</b>
            </span>
            <span className={`fb-ok ${state?.ok ? "is-ok" : "is-bad"}`}>
              {state?.ok ? "两面不变量全过" : "不变量破裂"}
            </span>
          </>
        ) : (
          <span className="fb-num muted">读取归类状态…</span>
        )}
        {err && <span className="err">归类服务不可用：{err}</span>}
      </div>
    </div>
  );
}

function Panel({ title, data, err, busy, onRefresh, extra }) {
  return (
    <section className="panel">
      <div className="panel-tools">
        {onRefresh && (
          <button type="button" disabled={busy} onClick={onRefresh}>
            {busy ? "处理中…" : "刷新"}
          </button>
        )}
        {extra}
      </div>
      {err && <p className="err">{err}</p>}
      {data?.ok === true && <span className="chip ok">本项过关</span>}
      {data?.ok === false && <span className="chip bad">本项未过</span>}
      <h2>{data?.title || title}</h2>
      <p className="summary">{data?.summary || (busy ? "读取中…" : "暂无数据")}</p>
      {data?.grid && <BeatGrid grid={data.grid} />}
      {!!data?.lines?.length && (
        <ol className="facts">
          {data.lines.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ol>
      )}
      {data?.report && <pre className="memo">{data.report}</pre>}
      {data?.table?.headers && (
        <table>
          <thead>
            <tr>
              {data.table.headers.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data.table.rows || []).map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function useUi(path, method = "GET", { reloadOnMode = false } = {}) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const inflight = useRef(false);
  const load = useCallback(async () => {
    if (inflight.current) return;
    inflight.current = true;
    setBusy(true);
    setErr("");
    try {
      const d = await api(path, method === "POST" ? { method: "POST", body: "{}" } : undefined);
      setData(d);
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      setBusy(false);
      inflight.current = false;
    }
  }, [path, method]);
  useEffect(() => {
    if (method === "GET") load();
  }, [load, method]);
  // 全局前肩归类切换后：GET 页自动重取；显式声明的 POST 页（肩宽/邻签/通关）重跑，
  // 使页内有效集合与新归类立即一致，而不是留着切换前的快照结论。
  useEffect(() => {
    const onMode = () => {
      if (method === "GET" || reloadOnMode) load();
    };
    window.addEventListener(FRONT_MODE_EVENT, onMode);
    return () => window.removeEventListener(FRONT_MODE_EVENT, onMode);
  }, [load, method, reloadOnMode]);
  return { data, err, busy, load };
}

function Page({ title, path, method = "GET", runLabel, reloadOnMode = false }) {
  const { data, err, busy, load } = useUi(path, method, { reloadOnMode });
  return (
    <Panel
      title={title}
      data={data}
      err={err}
      busy={busy}
      onRefresh={method === "GET" ? load : undefined}
      extra={
        method === "POST" ? (
          <button type="button" disabled={busy} onClick={load}>
            {busy ? "执行中…" : runLabel || "执行"}
          </button>
        ) : null
      }
    />
  );
}

function Shell({ children }) {
  return (
    <div className="frame">
      <header className="mast">
        <div>
          <p className="eyebrow">扫描线时序工作台</p>
          <h1>场序</h1>
        </div>
        <p className="blurb">
          把行场同步、消隐肩、有效窗和综合净室摊在可核对的杂志栏里。不是队列水位台，也不是温度格网台。
        </p>
      </header>
      <FrontSwitch />
      <div className="body">
        <main className="stage">{children}</main>
        <aside className="index">
          <p className="index-label">索引</p>
          <nav>
            {NAV.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "on" : "")}>
                {label}
              </NavLink>
            ))}
          </nav>
        </aside>
      </div>
      <footer className="chrono">
        <span>行拍</span>
        <i />
        <span>场拍</span>
        <i />
        <span>有效窗</span>
        <i />
        <span>综合</span>
      </footer>
    </div>
  );
}

export default function App() {
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Page title="时序总册" path="/api/catalog" />} />
        <Route path="/hline" element={<Page title="行距刻度" path="/api/hline" method="POST" runLabel="跑行距" />} />
        <Route path="/vline" element={<Page title="场距刻度" path="/api/vline" />} />
        <Route path="/sync" element={<Page title="同步脉宽" path="/api/sync" />} />
        <Route path="/porch" element={<Page title="消隐肩宽" path="/api/porch" method="POST" runLabel="跑肩宽" reloadOnMode />} />
        <Route path="/window" element={<Page title="有效窗格" path="/api/window" />} />
        <Route path="/coords" element={<Page title="坐标校尺" path="/api/coords" />} />
        <Route path="/synth" element={<Page title="综合净室" path="/api/synth" method="POST" runLabel="跑综合" />} />
        <Route path="/dual" element={<Page title="双册对读" path="/api/dual" />} />
        <Route path="/neighbor" element={<Page title="邻签禁串" path="/api/neighbor" method="POST" runLabel="跑邻签" reloadOnMode />} />
        <Route path="/suite" element={<Page title="通关总页" path="/api/suite" method="POST" runLabel="跑通关" reloadOnMode />} />
        <Route path="/guide" element={<Page title="使用须知" path="/api/guide" />} />
      </Routes>
    </Shell>
  );
}
