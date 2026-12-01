"""Bước 5: kiểm tra kết quả bằng code (không dựa vào việc model tự đọc lại).

    python verify.py INPUT.xlsx WORK_DIR OUTPUT.xlsx [--mode replace|bilingual]

Kiểm tra từng bản dịch (thiếu, còn tiếng Nhật, mất từ phải giữ nguyên, lời dẫn thừa, quá dài) và cấu trúc file
(cùng danh sách part, part không có chữ thì giữ nguyên từng byte, XML hợp lệ, số công thức không đổi).
Mục lỗi được bỏ khỏi translations.json và ghi chú vào flags.json để next_batch.py đưa lại cho dịch lần nữa;
sau 3 lần verify thì chỉ báo cáo. In dòng cuối: RESULT: CLEAN | RETRY | UNRESOLVED.
"""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # chạy được cả khi python bỏ thư mục script khỏi sys.path

import argparse
import re
import sys
import unicodedata
import zipfile

from common import MAX_VERIFY_RUNS, SRC_RE, Cfg, Work, keep_terms, load_dictionary
import xlsx_xml

ALLOWED_CHANGE = re.compile(
    r"^xl/(sharedStrings|workbook|worksheets/[^/]+|comments[^/]*|comments/[^/]+|drawings/drawing[^/]*|"
    r"charts/chart[^/]*|diagrams/data[^/]*|tables/table[^/]*)\.xml$")
CHATTER = re.compile(r"^\s*(here is|here's|sure|certainly|of course|translation\s*:|the translation|以下)", re.I)
RE_NUM = re.compile(r"\d+(?:\.\d+)?")


def numbers(text):
    return set(RE_NUM.findall(unicodedata.normalize("NFKC", text).replace(",", "")))


def item_issues(src, tr, keep):
    errors, warns = [], []
    if not tr:
        return ["chưa có bản dịch"], warns
    rest = tr
    for t in keep:
        if t not in tr:
            errors.append("mất từ phải giữ nguyên 「%s」" % t)
        rest = rest.replace(t, "")
    m = SRC_RE.search(rest)
    if m:
        s = max(0, m.start() - 8)
        errors.append("còn tiếng Nhật «%s»" % rest[s:m.start() + 12].replace("\n", " "))
    if CHATTER.match(tr):
        errors.append("có lời dẫn thừa ở đầu bản dịch")
    if len(tr) > 8 * len(src) + 60:
        errors.append("bản dịch dài bất thường (%d ký tự so với %d)" % (len(tr), len(src)))
    if src.count("\n") != tr.count("\n"):
        warns.append("số dòng khác bản gốc (%d → %d)" % (src.count("\n") + 1, tr.count("\n") + 1))
    miss = sorted(numbers(src) - numbers(tr))
    if miss:
        warns.append("số có trong bản gốc nhưng không thấy trong bản dịch: %s" % ", ".join(miss[:6]))
    return errors, warns


def structure_issues(src_path, out_path, mode, dic):
    problems, info = [], {}
    with zipfile.ZipFile(src_path) as zi, zipfile.ZipFile(out_path) as zo:
        bad = zo.testzip()
        if bad:
            problems.append("file zip lỗi ở part %s" % bad)
        if [i.filename for i in zi.infolist()] != [i.filename for i in zo.infolist()]:
            problems.append("danh sách part của file kết quả khác file gốc")
        names = set(zi.namelist()) & set(zo.namelist())
        changed = [n for n in names if zi.read(n) != zo.read(n)]
        info["changed_parts"] = len(changed)
        for n in sorted(changed):
            if not ALLOWED_CHANGE.match(n):
                problems.append("part không chứa chữ mà bị thay đổi: %s" % n)
            if n.endswith(".xml") or n.endswith(".rels"):
                try:
                    xlsx_xml.parse(zo.read(n))
                except Exception as e:  # noqa: BLE001
                    problems.append("XML không hợp lệ ở %s: %s" % (n, e))
        f_in = sum(len(re.findall(rb"<f[ >/]", zi.read(n))) for n in zi.namelist() if n.startswith("xl/worksheets/"))
        f_out = sum(len(re.findall(rb"<f[ >/]", zo.read(n))) for n in zo.namelist() if n.startswith("xl/worksheets/"))
        info["formulas"] = f_in
        if f_in != f_out:
            problems.append("số công thức thay đổi (%d → %d)" % (f_in, f_out))
        residual = []
        if mode == "replace":
            units, _, _ = xlsx_xml.collect_parts(zo, zo.infolist(), Cfg())
            residual = [u.text for u in units if not dic or dic.needs_translation(u.text, SRC_RE)]
        info["residual"] = list(dict.fromkeys(residual))
    return problems, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("work")
    ap.add_argument("output")
    ap.add_argument("--mode", default="replace", choices=["replace", "bilingual"])
    a = ap.parse_args()
    w, dic = Work(a.work), load_dictionary()
    w.state["verify_runs"] = w.state.get("verify_runs", 0) + 1
    final = w.state["verify_runs"] >= MAX_VERIFY_RUNS
    errors, warns = {}, {}
    for i, it in w.items.items():
        e, wn = item_issues(it["text"], w.tr.get(i), it["keep"])
        if e:
            errors[i] = e
        if wn:
            warns[i] = wn
    problems, info = structure_issues(a.input, a.output, a.mode, dic)

    total = len(w.items)
    print("== Kết quả kiểm tra (lần %d/%d) ==" % (w.state["verify_runs"], MAX_VERIFY_RUNS))
    print("Chuỗi cần dịch: %d · có bản dịch hợp lệ: %d · lỗi: %d · cảnh báo: %d" % (
        total, total - len(errors), len(errors), len(warns)))
    print("Cấu trúc: %d part bị sửa · %d công thức · %d vấn đề cấu trúc" % (
        info["changed_parts"], info["formulas"], len(problems)))
    for p in problems:
        print("  CẤU TRÚC: " + p)
    if info["residual"]:
        print("Trong file kết quả còn %d đoạn có tiếng Nhật, ví dụ:" % len(info["residual"]))
        for t in info["residual"][:5]:
            print("  - " + t[:60].replace("\n", " "))
    for i in sorted(errors, key=int)[:30]:
        print("  LỖI [%s] %s → %s" % (i, w.items[i]["text"][:40].replace("\n", " "), "; ".join(errors[i])))
    for i in sorted(warns, key=int)[:20]:
        print("  XEM LẠI [%s] %s → %s" % (i, w.items[i]["text"][:40].replace("\n", " "), "; ".join(warns[i])))

    if errors and not final:
        for i, e in errors.items():
            w.flags[i] = e
            w.tr.pop(i, None)
        w.save()
        print("RESULT: RETRY — %d mục bị trả về hàng đợi. Chạy next_batch.py, dịch lại, save.py, apply.py, verify.py." % len(errors))
        sys.exit(1)
    w.save()
    if errors or problems or info["residual"]:
        print("RESULT: UNRESOLVED — %d mục chưa khắc phục được, nêu rõ trong báo cáo cuối." % len(errors))
        sys.exit(2)
    print("RESULT: CLEAN")


if __name__ == "__main__":
    main()
