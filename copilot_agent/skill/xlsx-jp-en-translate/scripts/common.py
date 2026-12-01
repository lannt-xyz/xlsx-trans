"""Phần dùng chung của các script: cấu hình, từ điển, bảng thuật ngữ, đọc/ghi thư mục làm việc."""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dictionary  # noqa: E402
import xlsx_xml  # noqa: E402

JP_PATTERN = "[぀-ヿ㐀-䶿一-鿿ｦ-ﾟ]"
SRC_RE = re.compile(JP_PATTERN)
# Cỡ một lô: tối đa bấy nhiêu mục HOẶC bấy nhiêu ký tự gốc (cái nào chạm trước). Lô lớn = ít lệnh hơn nhưng mỗi câu trả lời dài hơn.
BATCH_ITEMS = int(os.environ.get("XLSX_TRANSLATE_BATCH_ITEMS", "300"))
BATCH_CHARS = int(os.environ.get("XLSX_TRANSLATE_BATCH_CHARS", "30000"))
# Số lô tối đa agent được dịch trong MỘT lượt trả lời; chạm mức này save.py --next bảo agent dừng và nhờ người dùng nhắn "tiếp tục".
TURN_BATCHES = int(os.environ.get("XLSX_TRANSLATE_TURN_BATCHES", "2"))
MAX_VERIFY_RUNS = 3  # lần verify cuối cùng chỉ báo cáo, không trả đoạn nào về hàng đợi dịch lại


class Cfg(object):
    """Cấu hình tối thiểu mà xlsx_xml.collect_parts cần (giống cấu hình mặc định của app)."""

    def __init__(self, mode="replace"):
        self.src_re = SRC_RE
        self.mode = mode
        self.cell_sep = "\n"
        self.shape_sep = " / "
        self.targets = {"cells": True, "shapes": True, "charts": True, "diagrams": True,
                        "comments": True, "table_headers": True}


def find_resource(name):
    """Tìm file tài nguyên (dictionary.txt, glossary.txt) cạnh script, ở ../resources hoặc thư mục hiện tại."""
    for d in (os.path.join(HERE, "..", "resources"), HERE, os.getcwd()):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def load_dictionary():
    p = find_resource("dictionary.txt")
    return dictionary.Dictionary.load([p]) if p else dictionary.Dictionary()


def load_glossary():
    """[(JP, EN)] từ glossary.txt, mỗi dòng 'JP = EN'; dòng bắt đầu bằng # là ghi chú."""
    p = find_resource("glossary.txt")
    out = []
    if p:
        with open(p, encoding="utf-8-sig") as f:
            for raw in f:
                line = raw.strip()
                if line and not line.startswith("#") and "=" in line:
                    jp, en = line.split("=", 1)
                    if jp.strip() and en.strip():
                        out.append((jp.strip(), en.strip()))
    return out


def keep_terms(dic, text):
    """Các từ trong từ điển xuất hiện trong text (từ dài khớp trước), không trùng, theo thứ tự xuất hiện."""
    rx = dic._regex() if dic else None
    return list(dict.fromkeys(rx.findall(text))) if rx else []


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


class Work(object):
    """Thư mục làm việc: units.json (đề bài), translations.json (bản dịch đã lưu), flags.json (đoạn bị verify trả về)."""

    def __init__(self, path):
        self.dir = path
        self.units_path = os.path.join(path, "units.json")
        self.tr_path = os.path.join(path, "translations.json")
        self.flags_path = os.path.join(path, "flags.json")
        self.state_path = os.path.join(path, "state.json")
        self.units = read_json(self.units_path)
        if self.units is None:
            sys.exit("Chưa có units.json trong %s. Chạy extract.py trước." % path)
        self.items = {str(it["id"]): it for it in self.units["items"]}
        self.tr = read_json(self.tr_path, {})
        self.flags = read_json(self.flags_path, {})
        self.state = read_json(self.state_path, {"verify_runs": 0})
        self.state.setdefault("turn_batches", 0)

    def save(self):
        write_json(self.tr_path, self.tr)
        write_json(self.flags_path, self.flags)
        write_json(self.state_path, self.state)

    def pending(self):
        return [i for i in sorted(self.items, key=int) if i not in self.tr]


def to_br(text):
    return text.replace("\r\n", "\n").replace("\n", "<br>")


def from_br(text):
    return re.sub(r"<br\s*/?>", "\n", text, flags=re.I)


RE_ITEM = re.compile(r"^\s*\[(\d+)\]\s?(.*)$")


def parse_items(text):
    """'[n] bản dịch' mỗi mục một dòng; dòng không có [n] nối vào mục trước (như <br>); bỏ dòng ``` ."""
    items, cur = {}, None
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.strip().startswith("```"):
            continue
        m = RE_ITEM.match(line)
        if m:
            cur = m.group(1)
            items[cur] = m.group(2)
        elif cur is not None and line.strip():
            items[cur] += "<br>" + line.strip()
    return {k: from_br(v).strip() for k, v in items.items()}
