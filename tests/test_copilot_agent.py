"""Gói skill cho Copilot Agent (copilot_agent/): chạy trọn quy trình extract → dịch → save → apply → verify."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import fixtures as fx
from tests.fixtures import default_cfg, patch_translate, read_zip
from xlsx_trans import pipeline

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "copilot_agent" / "skill" / "xlsx-jp-en-translate"
S = SKILL / "scripts"


def run(script, *args, check=True, stdin=None, env=None):
    import os
    p = subprocess.run([sys.executable, "-I", str(S / script), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", cwd=tempfile.gettempdir(), input=stdin if stdin is not None else "",
                       env={**os.environ, **(env or {})})
    if check and p.returncode:
        raise AssertionError(f"{script} exit {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p


class TestCopilotSkill(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.src = fx.build_fixture(self.dir / "in.xlsx")
        self.work = self.dir / "work"
        self.out = self.dir / "out.xlsx"

    def units(self):
        return json.loads((self.work / "units.json").read_text(encoding="utf-8"))

    def translate_all(self, fmt=lambda i, t: f"Item {i}"):
        """Mô phỏng agent: lặp next_batch → dịch → save cho tới khi hết."""
        for _ in range(50):
            p = run("next_batch.py", self.work, "--max-items", 5)
            if "ALL DONE" in p.stdout:
                return
            lines = [ln for ln in p.stdout.splitlines() if ln.startswith("[")]
            self.assertTrue(lines)
            tr = self.dir / "tr.txt"
            tr.write_text("```\n" + "\n".join(f"{ln.split(']')[0]}] {fmt(ln.split(']')[0][1:], ln)}" for ln in lines) + "\n```",
                          encoding="utf-8")
            run("save.py", self.work, tr)
        self.fail("không hết lô")

    def test_shared_copies_match_sources(self):
        p = subprocess.run([sys.executable, str(ROOT / "copilot_agent" / "build.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_extract_finds_all_unique_texts(self):
        p = run("extract.py", self.src, self.work)
        self.assertIn(f"{fx.UNIQUE_COUNT} chuỗi khác nhau", p.stdout)
        self.assertEqual(len(self.units()["items"]), fx.UNIQUE_COUNT)

    def test_full_run_is_clean_and_equals_the_app_pipeline(self):
        run("extract.py", self.src, self.work)
        self.translate_all()
        run("apply.py", self.src, self.work, self.out)
        v = run("verify.py", self.src, self.work, self.out)
        self.assertIn("RESULT: CLEAN", v.stdout)

        by_text = {it["text"]: f"Item {it['id']}" for it in self.units()["items"]}
        ref = self.dir / "ref.xlsx"
        cfg = default_cfg()
        with patch_translate(lambda text, c: by_text[text]):
            pipeline.process_xlsx(self.src, ref, cfg, log=lambda m: None)
        self.assertEqual(read_zip(self.out), read_zip(ref))  # cùng kết quả byte-by-byte với app

    def test_resume_keeps_translations_for_same_file_and_resets_for_other(self):
        run("extract.py", self.src, self.work)
        tr = self.dir / "tr.txt"
        tr.write_text("[1] Item 1\n[2] Item 2", encoding="utf-8")
        run("save.py", self.work, tr)
        p = run("extract.py", self.src, self.work)
        self.assertIn("đã có bản dịch: 2", p.stdout)
        other = self.dir / "other.xlsx"
        other.write_bytes(self.src.read_bytes() + b"")  # cùng nội dung -> giữ
        zipdata = read_zip(self.src)
        import zipfile
        with zipfile.ZipFile(other, "w") as z:
            for n, d in zipdata.items():
                z.writestr(n, d.replace("りんご".encode(), "みかん".encode()) if n == fx.P_SHARED else d)
        p = run("extract.py", other, self.work)
        self.assertIn("đã có bản dịch: 0", p.stdout)

    def test_single_call_loop_with_stdin_and_next(self):
        run("extract.py", self.src, self.work)
        batch = run("next_batch.py", self.work).stdout
        for _ in range(50):
            lines = [ln for ln in batch.splitlines() if ln.startswith("[")]
            if not lines:
                break
            reply = "\n".join(f"{ln.split(']')[0]}] Item {ln.split(']')[0][1:]}" for ln in lines)
            batch = run("save.py", self.work, "--next", stdin=reply).stdout
        self.assertIn("ALL DONE", batch)
        self.assertEqual(len(json.loads((self.work / "translations.json").read_text(encoding="utf-8"))), fx.UNIQUE_COUNT)

    def test_turn_limit_stops_the_round_and_extract_resumes_it(self):
        env = {"XLSX_TRANSLATE_TURN_BATCHES": "2"}
        run("extract.py", self.src, self.work, env=env)
        batch = run("next_batch.py", self.work, "--max-items", 3).stdout
        rounds = 0
        for _ in range(30):
            lines = [ln for ln in batch.splitlines() if ln.startswith("[")]
            if lines:
                reply = "\n".join(f"{ln.split(']')[0]}] Item {ln.split(']')[0][1:]}" for ln in lines)
                batch = run("save.py", self.work, "--next", "--max-items", 3, stdin=reply, env=env).stdout
            if "ALL DONE" in batch:
                break
            if "TURN LIMIT" in batch:
                rounds += 1
                self.assertIn("tiếp tục", batch)
                self.assertNotIn("[", batch.split("TURN LIMIT")[1].split("DỪNG")[0])  # không lộ lô mới
                saved = json.loads((self.work / "translations.json").read_text(encoding="utf-8"))
                self.assertEqual(len(saved), 6 * rounds if rounds < 3 else len(saved))
                run("extract.py", self.src, self.work, env=env)  # người dùng nhắn "tiếp tục"
                batch = run("next_batch.py", self.work, "--max-items", 3).stdout
        else:
            self.fail("không kết thúc")
        self.assertGreaterEqual(rounds, 2)
        self.assertEqual(len(json.loads((self.work / "translations.json").read_text(encoding="utf-8"))), fx.UNIQUE_COUNT)

    def test_default_batch_is_large_and_env_can_shrink_it(self):
        run("extract.py", self.src, self.work)
        p = run("next_batch.py", self.work)
        self.assertEqual(len([ln for ln in p.stdout.splitlines() if ln.startswith("[")]), fx.UNIQUE_COUNT)
        small = run("next_batch.py", self.work, env={"XLSX_TRANSLATE_BATCH_ITEMS": "4"})
        self.assertEqual(len([ln for ln in small.stdout.splitlines() if ln.startswith("[")]), 4)
        from importlib import util
        spec = util.spec_from_file_location("c", S / "common.py")
        sys.path.insert(0, str(S))
        try:
            mod = util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(S))
        self.assertEqual((mod.BATCH_ITEMS, mod.BATCH_CHARS, mod.TURN_BATCHES), (300, 30000, 2))

    def test_save_rejects_unknown_and_empty_items(self):
        run("extract.py", self.src, self.work)
        tr = self.dir / "tr.txt"
        tr.write_text("[1] ok\n[999] stray\n[2] ", encoding="utf-8")
        p = run("save.py", self.work, tr)
        self.assertIn("Đã lưu 1 mục, từ chối 2", p.stdout)

    def test_verify_flags_japanese_residue_then_retry_loop_converges(self):
        run("extract.py", self.src, self.work)
        self.translate_all(lambda i, t: "Item " + i + (" 日本語" if i == "1" else ""))
        run("apply.py", self.src, self.work, self.out)
        v = run("verify.py", self.src, self.work, self.out, check=False)
        self.assertEqual(v.returncode, 1)
        self.assertIn("RESULT: RETRY", v.stdout)
        self.assertIn("còn tiếng Nhật", v.stdout)
        nb = run("next_batch.py", self.work).stdout
        self.assertIn("Lần trước mục [1] bị lỗi", nb)
        self.assertEqual([ln for ln in nb.splitlines() if ln.startswith("[")][0][:3], "[1]")
        self.translate_all()
        run("apply.py", self.src, self.work, self.out)
        self.assertIn("RESULT: CLEAN", run("verify.py", self.src, self.work, self.out).stdout)

    def test_third_verify_reports_unresolved_without_requeue(self):
        run("extract.py", self.src, self.work)
        self.translate_all(lambda i, t: "Item " + i + (" 日本語" if i == "1" else ""))
        run("apply.py", self.src, self.work, self.out)
        codes = [run("verify.py", self.src, self.work, self.out, check=False).returncode]
        for _ in range(2):
            self.translate_all(lambda i, t: "Item " + i + (" 日本語" if i == "1" else ""))
            run("apply.py", self.src, self.work, self.out)
            codes.append(run("verify.py", self.src, self.work, self.out, check=False).returncode)
        self.assertEqual(codes, [1, 1, 2])
        self.assertIn("ALL DONE", run("next_batch.py", self.work).stdout)

    def test_verify_detects_structure_damage(self):
        run("extract.py", self.src, self.work)
        self.translate_all()
        run("apply.py", self.src, self.work, self.out)
        import zipfile
        bad = self.dir / "bad.xlsx"
        data = read_zip(self.out)
        data["xl/workbook.xml"] = data["xl/workbook.xml"] + b"<broken"
        with zipfile.ZipFile(bad, "w") as z:
            for n, d in data.items():
                z.writestr(n, d)
        v = run("verify.py", self.src, self.work, bad, check=False)
        self.assertEqual(v.returncode, 2)
        self.assertIn("XML không hợp lệ", v.stdout)

    def test_apply_refuses_to_overwrite_input(self):
        run("extract.py", self.src, self.work)
        p = run("apply.py", self.src, self.work, self.src, check=False)
        self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
