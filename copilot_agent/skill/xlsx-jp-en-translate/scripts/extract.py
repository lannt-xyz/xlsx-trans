"""Bước 1: lấy các đoạn chữ tiếng Nhật trong file xlsx ra thư mục làm việc.

    python extract.py INPUT.xlsx WORK_DIR

Tạo WORK_DIR/units.json (danh sách đoạn cần dịch, mỗi đoạn có id). Nếu WORK_DIR đã có bản dịch của CHÍNH file
này (cùng sha256) thì giữ lại để chạy tiếp, không dịch lại từ đầu.
"""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # chạy được cả khi python bỏ thư mục script khỏi sys.path

import os
import sys
import zipfile

from common import Work, Cfg, load_dictionary, keep_terms, read_json, sha256_file, write_json
import xlsx_xml


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__)
    src, work_dir = argv[1], argv[2]
    if not os.path.isfile(src):
        sys.exit("Không thấy file: %s" % src)
    if os.path.splitext(src)[1].lower() not in (".xlsx", ".xlsm"):
        sys.exit("Chỉ hỗ trợ .xlsx / .xlsm (file .xls cũ cần Save As .xlsx trước).")
    os.makedirs(work_dir, exist_ok=True)
    cfg, dic = Cfg(), load_dictionary()
    with zipfile.ZipFile(src) as zin:
        units, _, _ = xlsx_xml.collect_parts(zin, zin.infolist(), cfg)
    unique = list(dict.fromkeys(u.text for u in units))
    todo = [t for t in unique if not dic or dic.needs_translation(t, cfg.src_re)]
    items = [{"id": i, "text": t, "keep": keep_terms(dic, t)} for i, t in enumerate(todo, 1)]
    sha = sha256_file(src)
    old = read_json(os.path.join(work_dir, "units.json"), {})
    write_json(os.path.join(work_dir, "units.json"), {
        "sha256": sha, "input": os.path.basename(src), "total_units": len(units),
        "unique_texts": len(unique), "kept_by_dictionary": len(unique) - len(todo), "items": items,
    })
    if old.get("sha256") != sha:  # file khác -> bỏ bản dịch và trạng thái cũ
        for name in ("translations.json", "flags.json", "state.json"):
            p = os.path.join(work_dir, name)
            if os.path.isfile(p):
                os.remove(p)
    w = Work(work_dir)
    w.state["turn_batches"] = 0  # lượt làm việc mới (kể cả khi người dùng nhắn "tiếp tục"): ngân sách lô được đặt lại
    w.save()
    print("Tìm thấy %d đoạn chữ (%d chuỗi khác nhau); %d chuỗi chỉ gồm từ trong từ điển nên giữ nguyên." % (
        len(units), len(unique), len(unique) - len(todo)))
    print("Cần dịch: %d chuỗi · đã có bản dịch: %d · còn lại: %d" % (len(items), len(w.tr), len(w.pending())))


if __name__ == "__main__":
    main(sys.argv)
