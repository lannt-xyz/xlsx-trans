"""Bước 3 (lặp): lưu bản dịch của một lô.

    python save.py WORK_DIR FILE_BAN_DICH [FILE ...]
    python save.py WORK_DIR --status

FILE_BAN_DICH chứa các dòng `[n] bản dịch` (được phép bọc trong khối ```). `<br>` được đổi lại thành xuống dòng.
Mục nào không có trong đề bài hoặc dịch rỗng sẽ bị từ chối và nêu rõ. --status chỉ in tiến độ.
"""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # chạy được cả khi python bỏ thư mục script khỏi sys.path

import sys

from common import Work, parse_items


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    w = Work(argv[1])
    if argv[2] != "--status":
        saved = rejected = 0
        for path in argv[2:]:
            with open(path, encoding="utf-8-sig") as f:
                got = parse_items(f.read())
            for k, v in got.items():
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
        w.save()
        print("Đã lưu %d mục, từ chối %d." % (saved, rejected))
    pend = w.pending()
    print("Tiến độ: %d/%d mục đã dịch; còn %d%s" % (
        len(w.items) - len(pend), len(w.items), len(pend),
        (" (các id đầu: %s)" % ", ".join(pend[:15])) if pend else ""))


if __name__ == "__main__":
    main(sys.argv)
