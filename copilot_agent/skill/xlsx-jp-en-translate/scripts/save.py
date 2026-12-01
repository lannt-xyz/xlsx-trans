"""Bước 3 (lặp): lưu bản dịch của một lô.

    python save.py WORK_DIR FILE_BAN_DICH [FILE ...] [--next]
    python save.py WORK_DIR --next <<'EOF'      (đọc bản dịch từ stdin: lưu + in lô tiếp theo trong MỘT lệnh)
    [41] ...
    EOF
    python save.py WORK_DIR --status

--next: sau khi lưu, in luôn lô tiếp theo (ít lệnh hơn: mỗi lô chỉ cần một lần gọi). FILE_BAN_DICH chứa các dòng `[n] bản dịch` (được phép bọc trong khối ```). `<br>` được đổi lại thành xuống dòng.
Mục nào không có trong đề bài hoặc dịch rỗng sẽ bị từ chối và nêu rõ. --status chỉ in tiến độ.
"""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # chạy được cả khi python bỏ thư mục script khỏi sys.path

import sys

from common import Work, parse_items


def main(argv):
    args = [a for a in argv[1:] if a != "--next"]
    nxt = "--next" in argv[1:]
    if not args:
        sys.exit(__doc__)
    w = Work(args[0])
    files = [a for a in args[1:] if a != "--status"]
    if "--status" not in args and not files and not sys.stdin.isatty():
        files = ["-"]  # bản dịch đến từ stdin (heredoc)
    if not files and "--status" not in args and not nxt:
        sys.exit(__doc__)
    saved = rejected = 0
    for path in files:
        if path == "-":
            raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
        else:
            with open(path, encoding="utf-8-sig") as f:
                raw = f.read()
        for k, v in parse_items(raw).items():
            if k not in w.items:
                print("Bỏ qua [%s]: không có trong đề bài." % k)
                rejected += 1
            elif not v:
                print("Từ chối [%s]: bản dịch rỗng." % k)
                rejected += 1
            else:
                w.tr[k] = v
                w.flags.pop(k, None)
                saved += 1
    if files:
        w.save()
        print("Đã lưu %d mục, từ chối %d." % (saved, rejected))
    pend = w.pending()
    print("Tiến độ: %d/%d mục đã dịch; còn %d%s" % (
        len(w.items) - len(pend), len(w.items), len(pend),
        (" (các id đầu: %s)" % ", ".join(pend[:15])) if pend else ""))
    if nxt:
        import next_batch
        print()
        print(next_batch.build(w))


if __name__ == "__main__":
    main(sys.argv)
