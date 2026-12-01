"""Bước 3 (lặp): lưu bản dịch của một lô.

    python save.py WORK_DIR FILE_BAN_DICH [FILE ...] [--next] [--max-items N]
    python save.py WORK_DIR --next <<'EOF'      (đọc bản dịch từ stdin: lưu + in lô tiếp theo trong MỘT lệnh)
    [41] ...
    EOF
    python save.py WORK_DIR --status

--next: sau khi lưu, in luôn lô tiếp theo (ít lệnh hơn: mỗi lô chỉ cần một lần gọi). Sau XLSX_TRANSLATE_TURN_BATCHES
(mặc định 2) lô trong một lượt, lệnh in TURN LIMIT và bảo agent dừng để người dùng nhắn «tiếp tục» (extract.py đặt lại ngân sách). FILE_BAN_DICH chứa các dòng `[n] bản dịch` (được phép bọc trong khối ```). `<br>` được đổi lại thành xuống dòng.
Mục nào không có trong đề bài hoặc dịch rỗng sẽ bị từ chối và nêu rõ. --status chỉ in tiến độ.
"""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # chạy được cả khi python bỏ thư mục script khỏi sys.path

import sys

from common import BATCH_ITEMS, TURN_BATCHES, Work, parse_items


def main(argv):
    argv = list(argv)
    max_items = BATCH_ITEMS
    if "--max-items" in argv:  # chỉ để test; mặc định BATCH_ITEMS
        i = argv.index("--max-items")
        max_items = int(argv[i + 1])
        del argv[i:i + 2]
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
        if saved:
            w.state["turn_batches"] += 1
        w.save()
        print("Đã lưu %d mục, từ chối %d." % (saved, rejected))
    pend = w.pending()
    print("Tiến độ: %d/%d mục đã dịch; còn %d%s" % (
        len(w.items) - len(pend), len(w.items), len(pend),
        (" (các id đầu: %s)" % ", ".join(pend[:15])) if pend else ""))
    if nxt:
        import next_batch
        print()
        if pend and w.state["turn_batches"] >= TURN_BATCHES:
            print("TURN LIMIT: đã dịch %d lô trong lượt này; bản dịch đã được lưu an toàn (%d/%d mục)." % (
                w.state["turn_batches"], len(w.items) - len(pend), len(w.items)))
            print("DỪNG NGAY BÂY GIỜ. Không chạy thêm lệnh nào. Trả lời người dùng đúng một câu ngắn: "
                  "đã dịch %d/%d mục, hãy nhắn «tiếp tục» để dịch phần còn lại. (Đây là cách chạy bình thường, không phải lỗi.)" % (
                      len(w.items) - len(pend), len(w.items)))
        else:
            print(next_batch.build(w, max_items))


if __name__ == "__main__":
    main(sys.argv)
