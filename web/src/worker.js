// Runs the Python package itself in the browser, off the main thread.
let ready;

async function start() {
  const base = new URL(import.meta.env.BASE_URL, self.location.origin + self.location.pathname.replace(/assets\/[^/]*$/, ""));
  const { loadPyodide } = await import(/* @vite-ignore */ new URL("pyodide/pyodide.mjs", base).href);
  const py = await loadPyodide({ indexURL: new URL("pyodide/", base).href });
  const engine = await (await fetch(new URL("engine.zip", base))).arrayBuffer();
  py.unpackArchive(engine, "zip", { extractDir: "/engine" });
  py.runPython("import sys; sys.path.insert(0, '/engine')");
  return py;
}

function save(py, folder, file) {
  const path = `${folder}/${file.name.replace(/[^\w.\- ]/g, "_")}`;
  py.FS.writeFile(path, new Uint8Array(file.bytes));
  return path;
}

self.onmessage = async ({ data }) => {
  const { id, good, fresh, breaks } = data;
  try {
    ready ??= start();
    const py = await ready;
    py.runPython("import shutil, os; shutil.rmtree('/job', ignore_errors=True); os.makedirs('/job/good'); os.makedirs('/job/new')");
    // Each healthy file gets its own folder so two files with one name do not overwrite each other.
    const goodPaths = good.map((file, i) => {
      py.FS.mkdir(`/job/good/${i}`);
      return save(py, `/job/good/${i}`, file);
    });
    const newPath = save(py, "/job/new", fresh);
    py.globals.set("good_paths", py.toPy(goodPaths));
    py.globals.set("new_path", newPath);
    py.globals.set("breaks", py.toPy(breaks ?? []));
    const json = py.runPython(`
import json
from pathlib import Path
from datasentinel.view import inspect, spoil
if breaks:
    Path(new_path).write_text(spoil(Path(new_path).read_text(encoding="utf-8-sig"), breaks), encoding="utf-8")
json.dumps(inspect(good_paths, new_path, good_paths[-1] if len(good_paths) > 1 else None))
`);
    self.postMessage({ id, result: JSON.parse(json) });
  } catch (error) {
    const lines = String(error.message ?? error).trim().split("\n");
    self.postMessage({ id, error: lines[lines.length - 1].replace(/^\w+(Error|Exception): /, "") });
  }
};
