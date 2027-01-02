"""Put the Python engine and the Pyodide runtime where the page can load them. No CDN is used."""

import importlib.util
import shutil
import zipfile
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]
PUBLIC = WEB / "public"


def package_dir(name: str) -> Path:
    spec = importlib.util.find_spec(name)
    if spec and spec.origin:
        return Path(spec.origin).parent
    raise SystemExit(f"{name} is not installed: run pip install -e . first")


def main() -> None:
    PUBLIC.mkdir(exist_ok=True)
    sources = {"datasentinel": WEB.parent / "src" / "datasentinel"}
    sources.update({name: package_dir(name) for name in ("openpyxl", "et_xmlfile")})
    with zipfile.ZipFile(PUBLIC / "engine.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name, folder in sources.items():
            for path in sorted(folder.rglob("*.py")):
                archive.write(path, Path(name) / path.relative_to(folder))
    target = PUBLIC / "pyodide"
    target.mkdir(exist_ok=True)
    runtime = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
    for name in runtime:
        source = WEB / "node_modules" / "pyodide" / name
        if source.exists():
            shutil.copy2(source, target / name)


if __name__ == "__main__":
    main()
