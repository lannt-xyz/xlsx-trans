"""Bước 4: ghi bản dịch vào file xlsx mới (sửa trực tiếp XML nên giữ nguyên shape, biểu đồ, định dạng, công thức).

    python apply.py INPUT.xlsx WORK_DIR OUTPUT.xlsx [--mode replace|bilingual]

Mục chưa có bản dịch được giữ nguyên tiếng Nhật. Không bao giờ ghi đè INPUT.
"""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # chạy được cả khi python bỏ thư mục script khỏi sys.path

import argparse
import os
import sys
import zipfile

from common import Cfg, Work
import tables
import xlsx_xml


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("work")
    ap.add_argument("output")
    ap.add_argument("--mode", default="replace", choices=["replace", "bilingual"])
    a = ap.parse_args()
    if os.path.abspath(a.input) == os.path.abspath(a.output):
        sys.exit("OUTPUT phải khác INPUT.")
    w = Work(a.work)
    by_text = {it["text"]: w.tr.get(str(it["id"])) for it in w.items.values()}
    cfg = Cfg(a.mode)
    with zipfile.ZipFile(a.input) as zin:
        infos = zin.infolist()
        units, parsed, tbl = xlsx_xml.collect_parts(zin, infos, cfg)
        applied = 0
        for u in units:
            en = by_text.get(u.text)
            if not en:
                continue
            u.apply(en if a.mode == "replace" else "%s%s%s" % (u.text, u.sep, en))
            applied += 1
        xlsx_xml.dedupe_table_names(tbl)
        tables.sync(zin, infos, parsed, tbl, print)
        out_dir = os.path.dirname(os.path.abspath(a.output))
        os.makedirs(out_dir, exist_ok=True)
        xlsx_xml.write_package(zin, infos, a.output, parsed)
    print("Đã ghi %s: áp %d/%d đoạn chữ (đoạn chưa dịch giữ nguyên tiếng Nhật)." % (a.output, applied, len(units)))


if __name__ == "__main__":
    main()
