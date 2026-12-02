from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app as workbench_app


class TestSearchDiagnostics(unittest.TestCase):
    """
    验证关键词搜索诊断字段透传、中文停止原因映射及临时库持久化。
    """

    def setUp(self) -> None:
        self._orig_db_path = workbench_app.DB_PATH
        self._tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        workbench_app.DB_PATH = Path(self._tmp_dir.name) / "test_workbench.db"
        workbench_app.init_db()
        self.client = workbench_app.app.test_client()

    def tearDown(self) -> None:
        workbench_app.DB_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_search_sends_threshold_5_and_persists_diagnostics(self) -> None:
        captured_payload: dict = {}

        def fake_mcp_call(method: str, path: str, **kwargs):
            captured_payload.update(kwargs.get("payload") or {})
            return {
                "success": True,
                "data": {
                    "exhausted": True,
                    "scanned_count": 142,
                    "matched_count": 2,
                    "rounds": 9,
                    "stop_reason": "low_likes_threshold",
                    "feeds": [
                        {
                            "id": "6b0414ce000000001802f932",
                            "xsecToken": "tok1",
                            "noteCard": {
                                "type": "normal",
                                "displayTitle": "爆款笔记",
                                "user": {"userId": "u1", "nickname": "作者1"},
                                "interactInfo": {"likedCount": "10万+"},
                            },
                        },
                        {
                            "id": "6b0414ce000000001802f933",
                            "xsecToken": "tok2",
                            "noteCard": {
                                "type": "normal",
                                "displayTitle": "低赞过滤",
                                "user": {"userId": "u2", "nickname": "作者2"},
                                "interactInfo": {"likedCount": "50"},
                            },
                        },
                    ],
                },
            }

        with patch("app.mcp_call", side_effect=fake_mcp_call):
            resp = self.client.post("/api/search", json={"keyword": "课件"})

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(captured_payload.get("stop_after_no_match_scrolls"), 5)

        data = resp.get_json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["matched_count"], 1)
        self.assertEqual(data["scanned_count"], 142)
        self.assertEqual(data["rounds"], 9)
        self.assertTrue(data["exhausted"])
        self.assertEqual(data["stop_reason"], "low_likes_threshold")
        self.assertEqual(data["stop_reason_text"], "连续5屏无新增百赞笔记")

        latest_resp = self.client.get("/api/search/latest")
        self.assertEqual(latest_resp.status_code, 200)
        latest = latest_resp.get_json()
        self.assertEqual(latest["scanned_count"], 142)
        self.assertEqual(latest["matched_count"], 1)
        self.assertEqual(latest["rounds"], 9)
        self.assertEqual(latest["stop_reason"], "low_likes_threshold")
        self.assertEqual(latest["stop_reason_text"], "连续5屏无新增百赞笔记")

    def test_stagnant_stop_reason_maps_to_non_exhausted_label(self) -> None:
        def fake_mcp_call(method: str, path: str, **kwargs):
            return {
                "success": True,
                "data": {
                    "exhausted": False,
                    "scanned_count": 35,
                    "matched_count": 1,
                    "rounds": 5,
                    "stop_reason": "stagnant",
                    "feeds": [
                        {
                            "id": "6b0414ce000000001802f932",
                            "xsecToken": "tok1",
                            "noteCard": {
                                "type": "normal",
                                "displayTitle": "笔记1",
                                "user": {"userId": "u1", "nickname": "作者1"},
                                "interactInfo": {"likedCount": "200"},
                            },
                        }
                    ],
                },
            }

        with patch("app.mcp_call", side_effect=fake_mcp_call):
            resp = self.client.post("/api/search", json={"keyword": "网络测试"})

        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertFalse(data["exhausted"])
        self.assertEqual(data["stop_reason"], "stagnant")
        self.assertIn("加载停滞", data["stop_reason_text"])


if __name__ == "__main__":
    unittest.main()
