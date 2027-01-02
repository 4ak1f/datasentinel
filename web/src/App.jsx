import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import Strips from "./Strips.jsx";
import { ADVICE, BREAKS } from "./words.js";

const EXAMPLES = {
  jhu: {
    name: "the day a COVID-19 report changed all its headers",
    good: ["jhu-1.csv", "jhu-2.csv", "jhu-3.csv"],
    fresh: "jhu-new.csv",
    credit: ["Johns Hopkins CSSE COVID-19 daily reports, 19 to 22 March 2020, CC BY 4.0", "https://github.com/CSSEGISandData/COVID-19"],
  },
  airports: {
    name: "a list of airports you can break yourself",
    good: ["airports-1.csv", "airports-2.csv", "airports-3.csv"],
    fresh: "airports-new.csv",
    credit: ["300 rows of the datasets/airport-codes list, public domain (PDDL)", "https://github.com/datasets/airport-codes"],
  },
};

const read = async (file) => ({ name: file.name, bytes: await file.arrayBuffer() });
const fetchFile = async (name) => {
  const response = await fetch(`${import.meta.env.BASE_URL}examples/${name}`);
  if (!response.ok) throw new Error(`could not load the example ${name}`);
  return { name, bytes: await response.arrayBuffer() };
};

function Slot({ label, files, multiple, onFiles }) {
  const [over, setOver] = useState(false);
  const text = files.length === 0 ? label : files.length === 1 ? files[0].name : `${files.length} files`;
  return (
    <label
      className={`slot ${files.length ? "filled" : ""} ${over ? "over" : ""}`}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); onFiles([...e.dataTransfer.files]); }}
    >
      <input type="file" accept=".csv,.xlsx" multiple={multiple}
        onChange={(e) => { onFiles([...e.target.files]); e.target.value = ""; }} />
      {text}
    </label>
  );
}

export default function App() {
  const [good, setGood] = useState([]);
  const [fresh, setFresh] = useState(null);
  const [example, setExample] = useState(null);
  const [breaks, setBreaks] = useState([]);
  const [state, setState] = useState({ status: "idle" });
  const [focus, setFocus] = useState(null);
  const [theme, setTheme] = useState(() => {
    try { return localStorage.getItem("ds-theme"); } catch { return null; }
  });
  const worker = useRef(null);
  const job = useRef(0);

  useEffect(() => {
    if (!theme) return;
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("ds-theme", theme); } catch { /* private window */ }
  }, [theme]);

  useEffect(() => () => worker.current?.terminate(), []);

  function run(goodFiles, freshFile, breaking = []) {
    if (!worker.current) {
      worker.current = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
      worker.current.onmessage = ({ data }) => {
        if (data.id !== job.current) return; // an older request finished late
        setState(data.error ? { status: "error", error: data.error } : { status: "done", result: data.result, id: data.id });
      };
      worker.current.onerror = () => setState({ status: "error", error: "the checker could not start in this browser" });
    }
    job.current += 1;
    setFocus(null);
    setState({ status: "working" });
    worker.current.postMessage({ id: job.current, good: goodFiles, fresh: freshFile, breaks: breaking });
  }

  async function chooseGood(files) {
    const list = await Promise.all(files.map(read));
    list.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    setExample(null); setBreaks([]); setGood(list);
    if (list.length && fresh && !example) run(list, fresh);
  }

  async function chooseFresh(files) {
    if (!files.length) return;
    const file = await read(files[0]);
    const trusted = example ? [] : good;
    setExample(null); setBreaks([]); setFresh(file); setGood(trusted);
    if (trusted.length) run(trusted, file);
    else setState({ status: "idle" });
  }

  async function tryExample(key) {
    const chosen = EXAMPLES[key];
    setState({ status: "working" });
    try {
      const [trusted, file] = await Promise.all([Promise.all(chosen.good.map(fetchFile)), fetchFile(chosen.fresh)]);
      setGood(trusted); setFresh(file); setExample(key); setBreaks([]);
      run(trusted, file);
    } catch (error) {
      setState({ status: "error", error: error.message });
    }
  }

  function toggle(name) {
    const next = breaks.includes(name) ? breaks.filter((b) => b !== name) : [...breaks, name];
    setBreaks(next);
    run(good, fresh, next);
  }

  const result = state.status === "done" ? state.result : null;
  const errors = result?.findings.filter((f) => f.severity === "error") ?? [];
  const warnings = result?.findings.filter((f) => f.severity === "warning") ?? [];
  const dark = theme ? theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;

  return (
    <main>
      <header>
        <strong>DataSentinel</strong>
        <a href="https://github.com/4ak1f/datasentinel">Code and results</a>
        <button className="theme" onClick={() => setTheme(dark ? "light" : "dark")}>
          {dark ? "Light" : "Dark"} theme
        </button>
      </header>

      <h1>
        Compare{" "}
        <Slot label="this week’s file" files={fresh ? [fresh] : []} onFiles={chooseFresh} />{" "}
        with{" "}
        <Slot label="files you trust" files={good} multiple onFiles={chooseGood} />.
      </h1>
      <p className="lede">
        Drop a new export and one or more older ones that were fine. You will see what changed before it reaches a
        report. CSV or Excel. Your files are read in this browser and never uploaded.
      </p>
      <p className="tries">
        No files handy? Try{" "}
        <button onClick={() => tryExample("jhu")}>{EXAMPLES.jhu.name}</button> or{" "}
        <button onClick={() => tryExample("airports")}>{EXAMPLES.airports.name}</button>.
      </p>
      {example && (
        <p className="credit">
          Real data: <a href={EXAMPLES[example].credit[1]}>{EXAMPLES[example].credit[0]}</a>.
        </p>
      )}
      {example === "airports" && (
        <div className="breakers" role="group" aria-label="Break the airport file">
          {BREAKS.map(([name, label]) => (
            <button key={name} aria-pressed={breaks.includes(name)} onClick={() => toggle(name)}>{label}</button>
          ))}
        </div>
      )}

      <div role="status" className="status">
        {state.status === "working" && <p className="working">Reading the files. The first run takes a few seconds.</p>}
        {state.status === "error" && <p className="failed">That did not work: {state.error}. Check the file and try again.</p>}
        {result && (
          <motion.h2 key={state.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
            {errors.length
              ? `${errors.length} ${errors.length === 1 ? "thing" : "things"} would break a report`
              : warnings.length ? "Nothing broken, but look at these" : "Nothing changed that matters"}
          </motion.h2>
        )}
      </div>

      {result && (
        <>
          <p className="size">
            {result.rows.toLocaleString()} rows in the new file, usually about {Math.round(result.usual_rows).toLocaleString()}.
          </p>
          <Strips result={result} focus={focus} onFocus={setFocus} />
          <ul className="findings">
            <AnimatePresence initial>
              {[...errors, ...warnings].map((f, i) => (
                <motion.li
                  key={`${f.rule}-${f.column}-${f.message}`}
                  className={f.severity}
                  initial={{ opacity: 0, x: -12 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ delay: Math.min(i, 12) * 0.04 }}
                  onPointerEnter={() => f.column && setFocus(f.column)}
                  onPointerLeave={() => setFocus(null)}
                >
                  <span className="sev">{f.severity === "error" ? "Breaks" : "Check"}</span>
                  <p>
                    {f.column && <b>{f.column}: </b>}
                    {f.message}
                    <small>{ADVICE[f.rule]}</small>
                  </p>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        </>
      )}
    </main>
  );
}
