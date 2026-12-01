"""Đồng bộ code dùng chung từ xlsx_trans vào gói skill rồi nén thành dist/xlsx-jp-en-translate.zip.

    python copilot_agent/build.py            # đồng bộ + nén
    python copilot_agent/build.py --check    # chỉ kiểm tra các bản sao còn khớp nguồn (dùng trong test)
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = Path(__file__).resolve().parent / "skill" / "xlsx-jp-en-translate"
SCRIPTS = SKILL / "scripts"

# (file nguồn trong xlsx_trans, các thay thế khi chép sang skill)
SHARED = {
    "xlsx_xml.py": [],
    "dictionary.py": [],
    "tables.py": [("from .xlsx_xml import", "from xlsx_xml import")],
}


def expected(name):
    text = (ROOT / "xlsx_trans" / name).read_text(encoding="utf-8")
    for old, new in SHARED[name]:
        text = text.replace(old, new)
    return text


def stale():
    return [n for n in SHARED if not (SCRIPTS / n).exists() or (SCRIPTS / n).read_text(encoding="utf-8") != expected(n)]


def sync():
    for n in SHARED:
        (SCRIPTS / n).write_text(expected(n), encoding="utf-8", newline="\n")


def package():
    dist = Path(__file__).resolve().parent / "dist"
    dist.mkdir(exist_ok=True)
    out = dist / "xlsx-jp-en-translate.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(SKILL.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                z.write(p, Path("xlsx-jp-en-translate") / p.relative_to(SKILL))
    return out


if __name__ == "__main__":
    if "--check" in sys.argv:
        s = stale()
        print("Lỗi thời: " + ", ".join(s) if s else "OK")
        sys.exit(1 if s else 0)
    sync()
    print("Đã tạo", package())
