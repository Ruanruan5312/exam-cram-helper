import io
import json
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import doubao


class DoubaoTests(unittest.TestCase):
    def test_preview_and_changed_file_never_send(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(doubao.request, "build_opener") as op:
            f = Path(tmp) / "板书.png"
            f.write_bytes(b"one")
            with patch.object(sys, "argv", ["cmd", str(f)]), patch("sys.stdout", io.StringIO()):
                doubao.main()
            digest = doubao.prepare(f)[3]
            f.write_bytes(b"two")
            args = ["cmd", str(f), "--send", digest, "--output", str(f.with_suffix(".md"))]
            with patch.object(sys, "argv", args), patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
                doubao.main()
            op.assert_not_called()

    def test_both_modalities_offline(self):
        for ext, kind in [(".jpg", "image_url"), (".mp3", "input_audio")]:
            with tempfile.TemporaryDirectory() as tmp, patch.object(doubao.request, "build_opener") as op:
                f = Path(tmp) / ("input" + ext)
                f.write_bytes(b"test")
                out = f.with_suffix(".md")
                args = ["cmd", str(f), "--send", doubao.prepare(f)[3], "--output", str(out)]
                choice = {"finish_reason":"stop","message":{"content":"测试【转写结束】"}}
                op.return_value.open.return_value = io.BytesIO(json.dumps({"choices":[choice]}).encode())
                with patch.object(sys, "argv", args), patch.dict(doubao.os.environ, ARK_API_KEY="fake", ARK_IMAGE_MODEL="image", ARK_AUDIO_MODEL="audio"):
                    doubao.main()
                body = json.loads(op.return_value.open.call_args.args[0].data)
                self.assertEqual(body["messages"][0]["content"][0]["type"], kind)
                self.assertIn("测试", out.read_text(encoding="utf8"))
