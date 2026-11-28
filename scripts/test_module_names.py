"""Catches module-level names used but never imported or assigned.

Why this exists. `scripts/pubmed/mesh_key.py` and `explode.py` both read
`os.environ` without `import os`, and nobody noticed for two days -- because
`screen.py` does `sys.path.insert(0, $PUBMED_DIR/mesh)`, and the machine that
"verified" them had older copies of the same modules sitting in that directory.
The repo copies were shadowed and never once executed. Checking that paths
resolve cannot catch that; running the code can, but screen.py needs faiss,
torch and a 185 MB corpus, so it does not run in a test suite.

This is the cheap middle: parse each file, walk only module-level statements,
and flag any name that is loaded without being imported, assigned, or built in.
No imports are executed, so no dependencies are needed.

Run from the project root:  .venv/bin/python scripts/test_module_names.py
"""
import ast
import builtins
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def defined_and_used(tree):
    """(names bound at module level, [(name, lineno) loaded at module level])"""
    bound, used = set(), []
    for node in tree.body:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Import):
                for a in sub.names:
                    bound.add(a.asname or a.name.split(".")[0])
            elif isinstance(sub, ast.ImportFrom):
                for a in sub.names:
                    bound.add(a.asname or a.name)
            elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bound.add(sub.name)
            elif isinstance(sub, ast.Name):
                if isinstance(sub.ctx, (ast.Store, ast.Del)):
                    bound.add(sub.id)
                else:
                    used.append((sub.id, sub.lineno))
            elif isinstance(sub, ast.arg):
                bound.add(sub.arg)
            elif isinstance(sub, (ast.Global, ast.Nonlocal)):
                bound.update(sub.names)
            elif isinstance(sub, ast.ExceptHandler) and sub.name:
                bound.add(sub.name)          # `except X as e` binds e
            elif isinstance(sub, ast.comprehension):
                for t in ast.walk(sub.target):
                    if isinstance(t, ast.Name):
                        bound.add(t.id)
    return bound, used


def check(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    bound, used = defined_and_used(tree)
    known = bound | set(dir(builtins)) | {"__file__", "__name__", "__doc__"}
    seen, bad = set(), []
    for name, line in used:
        if name not in known and name not in seen:
            seen.add(name)
            bad.append((name, line))
    return bad


def main():
    files = sorted(
        p for p in ROOT.rglob("*.py")
        if ".venv" not in p.parts and "__pycache__" not in p.parts
        and "collections" not in p.parts
    )
    failures = 0
    for p in files:
        try:
            bad = check(p)
        except SyntaxError as e:
            print(f"FAIL {p.relative_to(ROOT)}: syntax error: {e}")
            failures += 1
            continue
        for name, line in bad:
            print(f"FAIL {p.relative_to(ROOT)}:{line}: "
                  f"'{name}' is used but never imported or assigned")
            failures += 1
    print(f"\nchecked {len(files)} files, {failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
