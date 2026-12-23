from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
target = root.parent / "puzzle-studio-release.zip"
entries = [root / name for name in (
    "package.json", "package-lock.json", "requirements.txt", "tsconfig.json",
    "vite.config.mjs", "index.html", "README.md", ".gitignore"
)]
for folder in ("src", "public", "scripts", "tests"):
    entries.extend(p for p in (root / folder).rglob("*")
                   if p.is_file() and not p.is_symlink()
                   and p.suffix in {".css",".tsx",".ts",".webp",".svg",".json",".jpg",".py",".mjs"}
                   and not any(s.startswith(".") or s in ("node_modules", "__pycache__")
                               for s in p.relative_to(root).parts))
with ZipFile(target, "x", ZIP_DEFLATED) as archive:
    for file in sorted(entries):
        archive.write(file, "puzzle-studio/" + file.relative_to(root).as_posix())
with ZipFile(target) as archive:
    assert archive.testzip() is None
    assert len(archive.namelist()) == len(entries)
    for file in entries:
        assert archive.read("puzzle-studio/" + file.relative_to(root).as_posix()) == file.read_bytes()
    print("Verified", len(entries), "files,", sum(p.stat().st_size for p in entries),
          "source bytes,", target.stat().st_size, "zip bytes")

