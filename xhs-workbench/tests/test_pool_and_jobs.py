from __future__ import annotations

import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import app as workbench_app


def make_feed_id_for_days_ago(days_ago: int, suffix: str) -> str:
    """
    按小红书 24 位 hex ObjectId 规则生成指定天数前的测试 feed_id。
    """
    beijing = timezone(timedelta(hours=8))
    ts = int((datetime.now(tz=beijing) - timedelta(days=days_ago)).timestamp())
    return f"{ts:08x}{suffix.zfill(16)}"


def make_raw_feed(feed_id: str, title: str, liked: str, token: str = "tok_x") -> dict:
    """
    构造模拟的 MCP 原始 feed 条目。
    """
    return {
        "id": feed_id,
        "xsecToken": token,
        "noteCard": {
            "type": "normal",
            "displayTitle": title,
            "user": {"userId": "u1", "nickname": "测试作者"},
            "interactInfo": {"likedCount": liked, "collectedCount": "50", "commentCount": "10", "sharedCount": "5"},
        },
    }


class TestKeywordPoolAndAsyncJobs(unittest.TestCase):
    """
    验证 O7 关键词累积笔记池合并/过滤/导出，以及 O8 后台搜索任务生命周期与 409 互斥。
    """

    def setUp(self) -> None:
        self._orig_db_path = workbench_app.DB_PATH
        self._tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        workbench_app.DB_PATH = Path(self._tmp_dir.name) / "test_pool_jobs.db"
        workbench_app.init_db()
        with workbench_app.SEARCH_JOBS_LOCK:
            workbench_app.SEARCH_JOBS.clear()
            workbench_app.SEARCH_JOB_ORDER.clear()
            workbench_app.ACTIVE_SEARCH_JOB_ID = ""
        self.client = workbench_app.app.test_client()

    def tearDown(self) -> None:
        workbench_app.DB_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_keyword_pool_union_7d_filter_and_export(self) -> None:
        id_a = make_feed_id_for_days_ago(1, "1")
        id_b = make_feed_id_for_days_ago(2, "2")
        id_c = make_feed_id_for_days_ago(1, "3")
        id_old = make_feed_id_for_days_ago(15, "4")

        run1_resp = {
            "success": True,
            "data": {
                "exhausted": True,
                "scanned_count": 60,
                "rounds": 3,
                "stop_reason": "no_more",
                "feeds": [
                    make_raw_feed(id_a, "笔记A", "200", "tok_a1"),
                    make_raw_feed(id_b, "笔记B", "300", "tok_b1"),
                    make_raw_feed(id_old, "历史老帖", "500", "tok_old"),
                ],
            },
        }
        run2_resp = {
            "success": True,
            "data": {
                "exhausted": True,
                "scanned_count": 55,
                "rounds": 3,
                "stop_reason": "low_likes_threshold",
                "feeds": [
                    make_raw_feed(id_a, "笔记A", "250", "tok_a2"),
                    make_raw_feed(id_c, "笔记C", "400", "tok_c1"),
                ],
            },
        }

        with patch("app.mcp_call", side_effect=[run1_resp, run2_resp]):
            r1 = self.client.post("/api/search", json={"keyword": "班主任"})
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r1.get_json()["new_count"], 3)

            r2 = self.client.post("/api/search", json={"keyword": "班主任"})
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r2.get_json()["new_count"], 1)

        pool_7d_resp = self.client.get("/api/search/pool?keyword=班主任&scope=7d")
        self.assertEqual(pool_7d_resp.status_code, 200)
        pool_7d = pool_7d_resp.get_json()
        self.assertEqual(pool_7d["count"], 3)
        self.assertEqual(pool_7d["pool_recent_count"], 3)
        self.assertEqual(pool_7d["pool_total_count"], 4)
        self.assertEqual([f["feed_id"] for f in pool_7d["feeds"]], [id_c, id_b, id_a])

        by_id = {f["feed_id"]: f for f in pool_7d["feeds"]}
        self.assertTrue(by_id[id_c]["is_new"])
        self.assertEqual(by_id[id_a]["seen_count"], 2)
        self.assertEqual(by_id[id_a]["liked"], 250)
        self.assertEqual(by_id[id_a]["xsec_token"], "tok_a2")
        self.assertFalse(by_id[id_b]["is_new"])

        pool_all_resp = self.client.get("/api/search/pool?keyword=班主任&scope=all")
        self.assertEqual(pool_all_resp.status_code, 200)
        self.assertEqual(pool_all_resp.get_json()["count"], 4)

        kw_resp = self.client.get("/api/search/keywords")
        self.assertEqual(kw_resp.status_code, 200)
        items = kw_resp.get_json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["keyword"], "班主任")
        self.assertEqual(items[0]["recent_count"], 3)
        self.assertEqual(items[0]["total_count"], 4)

        csv_resp = self.client.get("/api/export/search?format=csv&keyword=班主任&scope=7d")
        self.assertEqual(csv_resp.status_code, 200)
        csv_text = csv_resp.data.decode("utf-8-sig")
        self.assertIn("发现次数", csv_text)
        self.assertIn("笔记B", csv_text)
        self.assertNotIn("历史老帖", csv_text)

    def test_async_search_job_lifecycle_restore_and_409(self) -> None:
        entered = threading.Event()
        release = threading.Event()
        id_x = make_feed_id_for_days_ago(1, "9")

        def blocking_mcp_call(method: str, path: str, **kwargs):
            entered.set()
            release.wait(timeout=5)
            return {
                "success": True,
                "data": {
                    "exhausted": True,
                    "scanned_count": 40,
                    "rounds": 2,
                    "stop_reason": "no_more",
                    "feeds": [make_raw_feed(id_x, "异步测试笔记", "320")],
                },
            }

        with patch("app.mcp_call", side_effect=blocking_mcp_call):
            start_resp = self.client.post("/api/search/start", json={"keyword": "教辅资料"})
            self.assertEqual(start_resp.status_code, 200)
            job = start_resp.get_json()["job"]
            job_id = job["job_id"]
            self.assertEqual(job["status"], "running")

            self.assertTrue(entered.wait(timeout=2))

            cur_resp = self.client.get("/api/search/jobs/current")
            self.assertEqual(cur_resp.status_code, 200)
            cur = cur_resp.get_json()
            self.assertTrue(cur["has_active"])
            self.assertEqual(cur["job"]["job_id"], job_id)

            dup_resp = self.client.post("/api/search/start", json={"keyword": "其他词"})
            self.assertEqual(dup_resp.status_code, 409)
            self.assertIn("正在执行关键词采集", dup_resp.get_json()["error"])

            release.set()

            final_job = None
            for _ in range(50):
                detail = self.client.get(f"/api/search/jobs/{job_id}").get_json()["job"]
                if detail["status"] in {"done", "failed"}:
                    final_job = detail
                    break
                time.sleep(0.05)

            self.assertIsNotNone(final_job)
            self.assertEqual(final_job["status"], "done")
            self.assertEqual(final_job["result"]["matched_count"], 1)
            self.assertEqual(final_job["result"]["new_count"], 1)
            self.assertEqual(final_job["result"]["stop_reason"], "no_more")

        after_cur = self.client.get("/api/search/jobs/current").get_json()
        self.assertFalse(after_cur["has_active"])
        self.assertFalse(workbench_app.COLLECTION_RUN_LOCK.locked())


if __name__ == "__main__":
    unittest.main()
