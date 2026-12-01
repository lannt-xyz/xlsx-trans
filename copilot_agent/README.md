# Gói skill cho Copilot Agent: dịch Excel JP → EN tự động

Cùng cơ chế sửa XML của app (giữ shape, biểu đồ, định dạng, công thức), chạy trong code interpreter của Copilot.

## Dùng

1. `python copilot_agent/build.py` → tạo `copilot_agent/dist/xlsx-jp-en-translate.zip` (cũng đồng bộ `xlsx_xml.py`, `tables.py`,
   `dictionary.py` từ `xlsx_trans/`; test sẽ báo nếu bản sao trong skill lỗi thời).
2. Copilot: tải zip lên ở **Agents & Skills** (Copilot Chat) hoặc đính kèm skill vào agent (Copilot Studio).
   Nếu agent của bạn không có chỗ đính kèm skill: tải riêng các file trong `scripts/` và `resources/` vào phần Knowledge của agent
   (code interpreter chạy được trên file tải vào agent).
3. Dán nội dung `skill/xlsx-jp-en-translate/AGENT_INSTRUCTIONS.md` vào ô Instructions của agent.
4. Sửa `resources/dictionary.txt` (từ giữ nguyên tiếng Nhật) và `resources/glossary.txt` (thuật ngữ `JP = EN`) theo dự án rồi build lại.
5. Đính kèm file Excel và nhắn "dịch file này".

## Quy trình

`extract.py` → lặp (`next_batch.py` → model dịch → `save.py`) → `apply.py` → `verify.py` (kiểm tra bằng code; lỗi thì đưa lại cho
model dịch lại, tối đa 3 vòng) → báo cáo. Có thể nhắn "tiếp tục" để chạy tiếp khi phiên bị ngắt: `extract.py` giữ bản dịch đã lưu
nếu cùng một file.

## Thử nhanh trên máy

```
python scripts/extract.py in.xlsx work
python scripts/next_batch.py work
python scripts/save.py work tr.txt --next  # tr.txt: các dòng "[n] bản dịch"; --next in luôn lô tiếp theo
python scripts/apply.py in.xlsx work out.xlsx
python scripts/verify.py in.xlsx work out.xlsx
```
