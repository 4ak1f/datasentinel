import { useEffect, useMemo, useState } from "react";
import { motion } from "motion/react";

// Where each column stands: the new file's order, with lost columns left as gaps in their old place.
function arrange(result) {
  const present = result.columns.map((c) => ({ ...c, key: c.was }));
  const names = new Set(present.map((c) => c.key));
  result.expected.forEach((old, i) => {
    if (!names.has(old.name)) {
      present.splice(Math.min(i, present.length), 0, { key: old.name, name: old.name, status: "gone", cells: [] });
    }
  });
  const order = result.expected.map((c) => c.name);
  const rank = (c) => (order.includes(c.key) ? order.indexOf(c.key) : order.length + 1);
  return { before: [...present].sort((a, b) => rank(a) - rank(b)), after: present };
}

const LABEL = { ok: "unchanged", problem: "has problems", renamed: "renamed", new: "new", gone: "missing" };

export default function Strips({ result, focus, onFocus }) {
  const { before, after } = useMemo(() => arrange(result), [result]);
  const [settled, setSettled] = useState(false);
  const [at, setAt] = useState(null); // {y: 0..1, key}
  useEffect(() => {
    setSettled(false);
    const t = setTimeout(() => setSettled(true), 650);
    return () => clearTimeout(t);
  }, [result]);
  const columns = settled ? after : before;
  // A column has moved when it no longer follows the same neighbour among the columns both files share.
  const moved = useMemo(() => {
    const shared = (list) => list.filter((c) => c.status !== "gone" && c.status !== "new").map((c) => c.key);
    const was = shared(before);
    return new Set(shared(after).filter((key, i) => was[i] !== key));
  }, [before, after]);

  const pick = (key, y) => setAt({ key, y: Math.max(0, Math.min(0.999, y)) });
  const shown = at && columns.find((c) => c.key === at.key);
  const cell = shown?.cells.length ? shown.cells[Math.floor(at.y * shown.cells.length)] : null;

  return (
    <section aria-label="The new file, one ribbon per column">
      <div className="ribbons" onPointerLeave={() => setAt(null)}>
        {columns.map((column) => (
          <motion.button
            layout
            transition={{ type: "spring", duration: 0.8, bounce: 0.15 }}
            key={column.key}
            className={`ribbon ${column.status} ${moved.has(column.key) ? "moved" : ""} ${focus === column.key ? "focus" : focus ? "dim" : ""}`}
            aria-label={`${column.name}${column.status === "renamed" ? ` ${column.was}` : ""}${moved.has(column.key) ? " moved" : ""}: ${LABEL[column.status]}. Use up and down arrows to read values.`}
            onFocus={() => { onFocus(column.key); pick(column.key, 0); }}
            onBlur={() => { onFocus(null); setAt(null); }}
            onPointerEnter={() => onFocus(column.key)}
            onPointerLeave={() => onFocus(null)}
            onPointerMove={(e) => {
              const box = e.currentTarget.querySelector("svg").getBoundingClientRect();
              pick(column.key, (e.clientY - box.top) / box.height);
            }}
            onKeyDown={(e) => {
              if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
              e.preventDefault();
              const step = 1 / Math.max(column.cells.length, 1);
              pick(column.key, (at?.y ?? 0) + (e.key === "ArrowDown" ? step : -step) + step / 100);
            }}
          >
            <span className="name">
              {column.name}
              {column.status === "renamed" && <> <s>{column.was}</s></>}
              {moved.has(column.key) && <> <em>moved</em></>}
            </span>
            <svg viewBox={`0 0 10 ${Math.max(column.cells.length, 1)}`} preserveAspectRatio="none" aria-hidden="true">
              {column.cells.map((c, i) => (
                <rect key={c.row} x="0" y={i} width="10" height="0.82" className={c.state} />
              ))}
            </svg>
          </motion.button>
        ))}
        {at && <div className="ruler" style={{ "--y": at.y }} aria-hidden="true" />}
      </div>
      <p className="readout" aria-live="polite">
        {shown && cell
          ? <>Row {cell.row}, <b>{shown.name}</b>: {cell.value === "" ? <i>empty</i> : <span>{cell.value}</span>}</>
          : shown ? <><b>{shown.name}</b> is not in this file.</> : "Point at a ribbon to read a row."}
      </p>
      <p className="legend">
        <span className="k ok">as expected</span>
        <span className="k odd">unusual</span>
        <span className="k empty">empty</span>
      </p>
    </section>
  );
}
