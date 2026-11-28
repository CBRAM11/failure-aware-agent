"""Sandbox: the only way the agent can touch a repo.

Each task gets a fresh copy of its repo and its own virtual environment.
The agent can only run `python ...` and `pip ...` commands (no shell tricks),
and can only read and write files inside its repo copy. pip is forced to install
from the offline wheelhouse, so experiments are fast and repeatable.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

MAX_OUTPUT = 3000
SHELL_OPERATORS = {";", "|", "||", "&", "&&", ">", ">>", "<", "2>", "2>&1"}


class Sandbox:
    def __init__(self, repo_src: Path, workdir: Path, wheelhouse: Path, timeout: int = 90):
        self.wheelhouse = Path(wheelhouse).resolve()
        self.timeout = timeout
        self.root = Path(workdir).resolve()
        if self.root.exists():
            shutil.rmtree(self.root)
        self.repo = self.root / "repo"
        shutil.copytree(repo_src, self.repo)
        self.venv = self.root / "venv"
        bindir = "Scripts" if os.name == "nt" else "bin"
        exe = "python.exe" if os.name == "nt" else "python"
        self.python = str(self.venv / bindir / exe)
        self.env_rebuilds = 0  # how often reset_env had to fall back to a full rebuild
        self._make_venv()
        self.index = json.loads((self.wheelhouse / "index.json").read_text())
        self.commands_run = 0

    # ---------------------------------------------------------- environment
    def _make_venv(self):
        if self.venv.exists():
            shutil.rmtree(self.venv)
        subprocess.run([sys.executable, "-m", "venv", str(self.venv)], check=True, capture_output=True)
        self._baseline = self._freeze()
        self._baseline_site = self._site_entries()

    def _freeze(self) -> dict | None:
        """{normalized name: freeze line} of everything installed (pip included), or None if
        some line can't be parsed (e.g. an editable install)."""
        p = subprocess.run([self.python, "-m", "pip", "--disable-pip-version-check", "freeze", "--all"],
                           capture_output=True, text=True, env=self._env(), stdin=subprocess.DEVNULL)
        if p.returncode != 0:
            return None
        pkgs = {}
        for line in p.stdout.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*(==|@)", line)
            if not m:
                return None
            pkgs[re.sub(r"[-_.]+", "-", m.group(1)).lower()] = line
        return pkgs

    def _site_entries(self) -> set:
        sites = list(self.venv.glob("Lib/site-packages")) + list(self.venv.glob("lib/python*/site-packages"))
        return {f"{s.name}/{p.name}" for s in sites for p in s.iterdir()}

    def reset_env(self):
        """Bring the venv back to its freshly created state. The verifier calls this before every
        check, so only fixes recorded in the repo (e.g. requirements.txt) count, not packages the
        agent installed by hand.

        Fast path: uninstall every package that is not in the baseline `pip freeze` (one pip call).
        Falls back to deleting and recreating the venv if a baseline package was changed or removed,
        if freeze output can't be parsed, or if site-packages still differs afterwards (e.g. files
        written there directly), so the "nothing hand-installed survives" guarantee always holds."""
        current = self._freeze() if self.venv.exists() else None
        if current is None or self._baseline is None or \
                any(current.get(name) != line for name, line in self._baseline.items()):
            return self._rebuild()
        extra = [name for name in current if name not in self._baseline]
        if extra:
            p = subprocess.run([self.python, "-m", "pip", "--disable-pip-version-check", "uninstall", "-y",
                                *extra], capture_output=True, text=True, env=self._env(),
                               stdin=subprocess.DEVNULL)
            if p.returncode != 0:
                return self._rebuild()
        if self._site_entries() != self._baseline_site:
            return self._rebuild()

    def _rebuild(self):
        self.env_rebuilds += 1
        self._make_venv()

    @staticmethod
    def _env() -> dict:
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        return env

    # ------------------------------------------------------------ commands
    def _translate(self, cmd: str) -> list[str]:
        # No shell is ever used, so operators would just be passed as literal arguments.
        # Refuse them explicitly so the agent learns to run one command at a time.
        parts = shlex.split(cmd, posix=True)
        if any(p in SHELL_OPERATORS or p.startswith("<<") for p in parts):
            raise ValueError("Run one plain `python ...` or `pip ...` command at a time "
                             "(no pipes, redirects, heredocs or && chains). "
                             "For a quick script use `python -c \"...\"`.")
        if not parts:
            raise ValueError("Empty command.")
        head, rest = parts[0], parts[1:]
        if head in ("python", "python3"):
            if rest[:2] == ["-m", "pip"]:
                return self._pip(rest[2:])
            return [self.python, *rest]
        if head in ("pip", "pip3"):
            return self._pip(rest)
        raise ValueError(f"Command '{head}' is not allowed. Use `python ...` or `pip ...`, "
                         "or the file tools for reading/writing files.")

    def _pip(self, args: list[str]) -> list[str]:
        base = [self.python, "-m", "pip", "--disable-pip-version-check"]
        if args and args[0] == "install":
            return base + ["install", "--no-index", "--find-links", str(self.wheelhouse), *args[1:]]
        if args and args[0] in ("list", "show", "freeze", "uninstall", "check"):
            extra = ["-y"] if args[0] == "uninstall" and "-y" not in args else []
            return base + args + extra
        raise ValueError("Allowed pip commands: install, uninstall, list, show, freeze, check. "
                         "To see available versions use the list_versions tool.")

    def run(self, cmd: str) -> dict:
        """Run a command in the repo. Returns {ok, exit_code, output}."""
        self.commands_run += 1
        try:
            argv = self._translate(cmd)
        except ValueError as e:
            return {"ok": False, "exit_code": -1, "output": f"REFUSED: {e}"}
        try:
            # stdin=DEVNULL: a command that reads stdin (e.g. `python -`) must not hang on our terminal.
            p = subprocess.run(argv, cwd=self.repo, capture_output=True, text=True,
                               timeout=self.timeout, env=self._env(), stdin=subprocess.DEVNULL)
            out = (p.stdout or "") + (p.stderr or "")
            code = p.returncode
        except subprocess.TimeoutExpired:
            out, code = f"TIMEOUT after {self.timeout}s", -2
        if len(out) > MAX_OUTPUT:
            out = "...[truncated]...\n" + out[-MAX_OUTPUT:]
        return {"ok": code == 0, "exit_code": code, "output": out.strip()}

    # --------------------------------------------------------------- files
    def _path(self, rel: str) -> Path:
        p = (self.repo / rel).resolve()
        if p != self.repo and self.repo not in p.parents:
            raise ValueError("Path must stay inside the repo.")
        return p

    def list_files(self) -> str:
        files = sorted(str(p.relative_to(self.repo)).replace("\\", "/")
                       for p in self.repo.rglob("*") if p.is_file())
        return "\n".join(files)

    def snapshot(self, max_bytes: int = 50_000) -> dict:
        """{relative path: text} of every small text file in the repo (used to diff an attempt's changes)."""
        out = {}
        for p in self.repo.rglob("*"):
            if p.is_file() and p.stat().st_size <= max_bytes:
                try:
                    out[str(p.relative_to(self.repo)).replace("\\", "/")] = p.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    pass
        return out

    def read_file(self, rel: str) -> str:
        try:
            return self._path(rel).read_text()[:MAX_OUTPUT]
        except (OSError, ValueError) as e:
            return f"ERROR: {e}"

    def write_file(self, rel: str, content: str) -> str:
        try:
            p = self._path(rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
            return f"wrote {rel} ({len(content)} chars)"
        except (OSError, ValueError) as e:
            return f"ERROR: {e}"

    def rename_file(self, src: str, dst: str) -> str:
        try:
            self._path(src).rename(self._path(dst))
            return f"renamed {src} -> {dst}"
        except (OSError, ValueError) as e:
            return f"ERROR: {e}"

    # ------------------------------------------------------ package lookup
    def list_versions(self, package: str) -> str:
        info = self.index.get(package) or self.index.get(package.replace("_", "-"))
        if not info:
            return f"No package named '{package}'. Try search_packages."
        rows = [f"{v['version']}  requires={v['requires'] or '-'}  python={v['python'] or 'any'}"
                for v in info["versions"]]
        return f"{package} (import name: {info['module']})\n" + "\n".join(rows)

    def find_symbol(self, package: str, name: str) -> str:
        """Which available versions of `package` define `name` (a function, class or variable)?
        Reads the wheels in the offline index, the same way a developer would check the docs or
        source of each release. Used by full_v14 only."""
        import zipfile
        info = self.index.get(package) or self.index.get(package.replace("_", "-"))
        if not info:
            hits = [d for d, i in self.index.items() if i["module"] == package]
            if hits:
                package, info = hits[0], self.index[hits[0]]
        if not info:
            return f"No package named '{package}'. Try search_packages."
        pat = re.compile(rf"^\s*(?:def|class)\s+{re.escape(name)}\b|^\s*{re.escape(name)}\s*=", re.M)
        rows = []
        for v in info["versions"]:
            wheels = [w for stem in {package, package.replace("-", "_")}
                      for w in self.wheelhouse.glob(f"{stem}-{v['version']}-*.whl")]
            found = False
            if wheels:
                with zipfile.ZipFile(wheels[0]) as z:
                    found = any(pat.search(z.read(n).decode("utf-8", "replace"))
                                for n in z.namelist() if n.endswith(".py"))
            rows.append(f"{v['version']}: {'DEFINES' if found else 'does not define'} {name}"
                        f"  (requires={v['requires'] or '-'}, python={v['python'] or 'any'})")
        return f"{package} (import name: {info['module']})\n" + "\n".join(rows)

    def search_packages(self, query: str) -> str:
        q = query.lower().replace("_", "-")
        hits = [f"{d} (import name: {i['module']})" for d, i in self.index.items()
                if q in d.lower() or q in i["module"].lower().replace("_", "-")]
        return "\n".join(hits) if hits else f"No packages match '{query}'."

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)
