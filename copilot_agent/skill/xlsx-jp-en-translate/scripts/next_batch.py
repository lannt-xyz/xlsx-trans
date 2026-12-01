"""Bước 2 (lặp): in lô tiếp theo cần dịch.

    python next_batch.py WORK_DIR [--max-items 300] [--max-chars 30000]

In ra màn hình (và ghi WORK_DIR/next_batch.txt) các mục `[n] chữ gốc` chưa có bản dịch, kèm bảng thuật ngữ và
danh sách từ phải giữ nguyên tiếng Nhật áp dụng cho lô này. Đoạn bị verify.py trả về có thêm ghi chú lỗi.
In 'ALL DONE' khi không còn mục nào.
"""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # chạy được cả khi python bỏ thư mục script khỏi sys.path

import argparse
import os

from common import BATCH_CHARS, BATCH_ITEMS, Work, load_glossary, to_br


def build(w, max_items=BATCH_ITEMS, max_chars=BATCH_CHARS):
    """Văn bản lô tiếp theo (và ghi next_batch.txt); 'ALL DONE ...' khi hết."""
    pending = w.pending()
    total = len(w.items)
    if not pending:
        return "ALL DONE: %d/%d mục đã có bản dịch. Chạy apply.py rồi verify.py." % (total, total)
    chosen, chars = [], 0
    for i in pending:
        n = len(w.items[i]["text"])
        if chosen and (len(chosen) >= max_items or chars + n > max_chars):
            break
        chosen.append(i)
        chars += n
    texts = "\n".join(w.items[i]["text"] for i in chosen)
    keep = list(dict.fromkeys(t for i in chosen for t in w.items[i]["keep"]))
    gloss = [(jp, en) for jp, en in load_glossary() if jp in texts]
    out = ["# Dịch %d mục (còn lại sau lô này: %d). Trả lời đúng định dạng '[n] bản dịch', mỗi mục một dòng." % (
        len(chosen), len(pending) - len(chosen))]
    if keep:
        out.append("# GIỮ NGUYÊN tiếng Nhật, chép y nguyên từng ký tự: " + " | ".join(keep))
    for jp, en in gloss:
        out.append("# Thuật ngữ: %s = %s" % (jp, en))
    for i in chosen:
        for issue in w.flags.get(i, []):
            out.append("# Lần trước mục [%s] bị lỗi: %s" % (i, issue))
    out += ["[%s] %s" % (i, to_br(w.items[i]["text"])) for i in chosen]
    text = "\n".join(out)
    with open(os.path.join(w.dir, "next_batch.txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--max-items", type=int, default=BATCH_ITEMS)
    ap.add_argument("--max-chars", type=int, default=BATCH_CHARS)
    a = ap.parse_args()
    print(build(Work(a.work), a.max_items, a.max_chars))


if __name__ == "__main__":
    main()
