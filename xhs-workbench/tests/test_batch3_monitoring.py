from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import app as workbench_app


def make_feed_id_days_ago(days_ago: int, suffix: str) -> str:
    """
    生成距今指定天数的 24 位 hex 测试 feed_id。
    """
    beijing = timezone(timedelta(hours=8))
    ts = int((datetime.now(tz=beijing) - timedelta(days=days_ago)).timestamp())
    return f"{ts:08x}{suffix.zfill(16)}"


class TestBatch3MonitoringAndHardening(unittest.TestCase):
    """
    验证 O9 新笔记防误判、O10 增速窗口与近似值、O11.3 token 自动续期及 O12 连接关闭与趋势范围。
    """

    def setUp(self) -> None:
        self._orig_db_path = workbench_app.DB_PATH
        self._tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        workbench_app.DB_PATH = Path(self._tmp_dir.name) / "test_batch3.db"
        workbench_app.init_db()
        self.client = workbench_app.app.test_client()

    def tearDown(self) -> None:
        workbench_app.DB_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_o9_account_old_post_not_marked_new(self) -> None:
        id_existing = make_feed_id_days_ago(5, "1")
        id_old_resurfaced = make_feed_id_days_ago(90, "2")
        id_brand_new = make_feed_id_days_ago(0, "3")

        first_profile = {
            "success": True,
            "data": {
                "userBasicInfo": {"nickname": "测试博主"},
                "interactions": [
                    {"type": "fans", "name": "粉丝", "count": "1.2万"},
                    {"type": "follows", "name": "关注", "count": "50"},
                    {"type": "interaction", "name": "获赞与收藏", "count": "10万+"},
                ],
                "feeds": [
                    {"id": id_existing, "xsecToken": "t1", "noteCard": {"displayTitle": "已有笔记", "interactInfo": {"likedCount": "100"}}},
                ],
            },
        }
        second_profile = {
            "success": True,
            "data": {
                "userBasicInfo": {"nickname": "测试博主"},
                "interactions": [
                    {"type": "fans", "name": "粉丝", "count": "1.2万"},
                    {"type": "follows", "name": "关注", "count": "50"},
                    {"type": "interaction", "name": "获赞与收藏", "count": "10万+"},
                ],
                "feeds": [
                    {"id": id_existing, "xsecToken": "t1", "noteCard": {"displayTitle": "已有笔记", "interactInfo": {"likedCount": "120"}}},
                    {"id": id_old_resurfaced, "xsecToken": "t2", "noteCard": {"displayTitle": "90天前老帖", "interactInfo": {"likedCount": "80"}}},
                    {"id": id_brand_new, "xsecToken": "t3", "noteCard": {"displayTitle": "今天新帖", "interactInfo": {"likedCount": "30"}}},
                ],
            },
        }

        with patch("app.mcp_call", side_effect=[first_profile, second_profile]):
            acc_id, first_dto = workbench_app.upsert_account("u_test", "acc_tok", "测试博主")
            self.assertEqual(len(first_dto["new_notes"]), 0)
            self.assertIn("followers", first_dto["approx_fields"])
            self.assertIn("interactions", first_dto["approx_fields"])

            second_dto = workbench_app.refresh_account(acc_id)
            new_ids = [n["feed_id"] for n in second_dto["new_notes"]]
            self.assertEqual(new_ids, [id_brand_new])
            self.assertNotIn(id_old_resurfaced, new_ids)

    def test_o10_speed_min_window_and_approx_markers(self) -> None:
        now = datetime.now()
        t_latest = now.strftime("%Y-%m-%d %H:%M:%S")
        t_10s_ago = (now - timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S")
        t_60m_ago = (now - timedelta(minutes=60)).strftime("%Y-%m-%d %H:%M:%S")

        snaps_short = [
            {"captured_at": t_latest, "liked": 12000, "collected": 500, "comments": 20, "shared": 5, "approx_fields": "liked"},
            {"captured_at": t_10s_ago, "liked": 11999, "collected": 500, "comments": 20, "shared": 5, "approx_fields": "liked"},
        ]
        speed_short, _, too_short, _ = workbench_app.growth_speed_from_snapshots(snaps_short, ["liked", "collected", "comments", "shared"])
        self.assertTrue(too_short)
        self.assertIsNone(speed_short["liked"])

        snaps_valid = snaps_short + [
            {"captured_at": t_60m_ago, "liked": 11000, "collected": 440, "comments": 14, "shared": 5, "approx_fields": "liked"},
        ]
        speed_ok, window_min, too_short2, approx_fields = workbench_app.growth_speed_from_snapshots(snaps_valid, ["liked", "collected", "comments", "shared"])
        self.assertFalse(too_short2)
        self.assertAlmostEqual(window_min, 60.0, delta=0.5)
        self.assertEqual(speed_ok["liked"], 1000.0)
        self.assertEqual(speed_ok["collected"], 60.0)
        self.assertEqual(approx_fields, ["liked"])

    def test_o11_token_auto_renewal_and_expired_error_hint(self) -> None:
        fid = make_feed_id_days_ago(1, "a")
        with workbench_app.db_conn() as conn:
            now_s = workbench_app.now_text()
            conn.execute(
                "INSERT INTO note_watch(feed_id,xsec_token,title,author,user_id,cover,created_at,updated_at,last_error) VALUES(?,?,?,?,?,?,?,?, '')",
                (fid, "old_note_tok", "标题", "作者", "u_renew", "", now_s, now_s),
            )
            conn.execute(
                "INSERT INTO account_watch(user_id,xsec_token,nickname,created_at,updated_at,last_error) VALUES(?,?,?,?,?, '')",
                ("u_renew", "old_acc_tok", "作者", now_s, now_s),
            )

        search_resp = {
            "success": True,
            "data": {
                "exhausted": True,
                "scanned_count": 10,
                "rounds": 1,
                "stop_reason": "no_more",
                "feeds": [
                    {
                        "id": fid,
                        "xsecToken": "fresh_tok_999",
                        "noteCard": {
                            "type": "normal",
                            "displayTitle": "标题",
                            "user": {"userId": "u_renew", "nickname": "作者"},
                            "interactInfo": {"likedCount": "200"},
                        },
                    }
                ],
            },
        }
        with patch("app.mcp_call", return_value=search_resp):
            resp = self.client.post("/api/search", json={"keyword": "续期测试"})
            self.assertEqual(resp.status_code, 200)

        with workbench_app.db_conn() as conn:
            note_tok = conn.execute("SELECT xsec_token FROM note_watch WHERE feed_id=?", (fid,)).fetchone()["xsec_token"]
            acc_tok = conn.execute("SELECT xsec_token FROM account_watch WHERE user_id=?", ("u_renew",)).fetchone()["xsec_token"]
        self.assertEqual(note_tok, "fresh_tok_999")
        self.assertEqual(acc_tok, "fresh_tok_999")

        hint = workbench_app.format_watch_error(RuntimeError("笔记不可访问: 当前笔记暂时无法浏览"))
        self.assertIn("xsec_token 可能已过期", hint)

    def test_o12_db_conn_closes_history_range_and_data_dir(self) -> None:
        with workbench_app.db_conn() as conn:
            leaked_ref = conn
            conn.execute("SELECT 1").fetchone()
        with self.assertRaises(sqlite3.ProgrammingError):
            leaked_ref.execute("SELECT 1")

        # 验证 /history range 过滤
        now = datetime.now()
        with workbench_app.db_conn() as conn:
            now_s = workbench_app.now_text()
            cur = conn.execute(
                "INSERT INTO note_watch(feed_id,xsec_token,title,author,user_id,cover,created_at,updated_at,last_error) VALUES(?,?,?,?,?,?,?,?, '')",
                ("6b0414ce000000001802f999", "tok", "趋势测试", "作者", "u1", "", now_s, now_s),
            )
            nid = int(cur.lastrowid)
            for days_ago, likes in [(40, 100), (10, 200), (2, 300), (0, 400)]:
                ts = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
                conn.execute(
                    "INSERT INTO note_snapshots(note_id,captured_at,liked,collected,comments,shared,title,author,approx_fields,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (nid, ts, likes, 10, 2, 1, "趋势测试", "作者", "", "{}"),
                )

        r_24h = self.client.get(f"/api/notes/{nid}/history?range=24h").get_json()
        r_7d = self.client.get(f"/api/notes/{nid}/history?range=7d").get_json()
        r_30d = self.client.get(f"/api/notes/{nid}/history?range=30d").get_json()
        r_all = self.client.get(f"/api/notes/{nid}/history?range=all").get_json()
        self.assertEqual(len(r_24h["items"]), 1)
        self.assertEqual(len(r_7d["items"]), 2)
        self.assertEqual(len(r_30d["items"]), 3)
        self.assertEqual(len(r_all["items"]), 4)

        with patch.dict(os.environ, {"XHS_WORKBENCH_DATA_DIR": self._tmp_dir.name}):
            self.assertEqual(workbench_app.resolve_data_dir(), Path(self._tmp_dir.name).resolve())

    def test_dto_extracts_raw_counts_for_10w_plus_and_wan(self) -> None:
        with workbench_app.db_conn() as conn:
            now_s = workbench_app.now_text()
            cur = conn.execute(
                "INSERT INTO note_watch(feed_id,xsec_token,title,author,user_id,cover,created_at,updated_at,last_error) VALUES(?,?,?,?,?,?,?,?, '')",
                ("6b0414ce000000001802f888", "tok", "爆款笔记", "作者", "u2", "", now_s, now_s),
            )
            nid = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO note_snapshots(note_id,captured_at,liked,collected,comments,shared,title,author,approx_fields,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    nid, now_s, 100000, 25000, 910, 0, "爆款笔记", "作者", "",
                    '{"note":{"interactInfo":{"likedCount":"10万+","collectedCount":"2.5万","commentCount":"910","sharedCount":""}}}',
                ),
            )

        dto = workbench_app.note_dto(nid)
        self.assertEqual(dto["raw_counts"]["liked"], "10万+")
        self.assertEqual(dto["raw_counts"]["collected"], "2.5万")
        self.assertIn("liked", dto["approx_fields"])
        self.assertIn("collected", dto["approx_fields"])


if __name__ == "__main__":
    unittest.main()
