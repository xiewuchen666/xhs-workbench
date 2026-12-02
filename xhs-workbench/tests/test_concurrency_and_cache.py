from __future__ import annotations

import unittest
from unittest.mock import patch

import app as workbench_app


class TestConcurrencyAndCache(unittest.TestCase):
    """
    验证工作台全局任务锁、409 忙状态返回以及登录状态缓存行为。
    """

    def setUp(self) -> None:
        workbench_app.invalidate_login_status_cache()
        self.client = workbench_app.app.test_client()

    def tearDown(self) -> None:
        workbench_app.invalidate_login_status_cache()

    def test_status_uses_login_cache_and_force_refresh(self) -> None:
        login_calls = 0

        def fake_mcp_call(method: str, path: str, **kwargs):
            nonlocal login_calls
            if path == "/health":
                return {"success": True, "data": {"version": "test-v1"}}
            if path == "/api/v1/login/status":
                login_calls += 1
                return {"success": True, "data": {"is_logged_in": True, "username": "测试账号"}}
            if path == "/api/v1/login/cookies" and method == "DELETE":
                return {"success": True, "data": {}}
            raise AssertionError(f"unexpected mcp_call: {method} {path}")

        with patch("app.mcp_call", side_effect=fake_mcp_call), patch(
            "app.collection_enabled", return_value=False
        ), patch("app.set_setting"):
            for i in range(3):
                resp = self.client.get("/api/status")
                self.assertEqual(resp.status_code, 200)
                payload = resp.get_json()
                self.assertTrue(payload["ok"])
                self.assertTrue(payload["login"]["is_logged_in"])
                self.assertEqual(payload["login_cached"], i > 0)
                self.assertFalse(payload["busy"])
            self.assertEqual(login_calls, 1)

            resp_force = self.client.get("/api/status?force=1")
            self.assertEqual(resp_force.status_code, 200)
            self.assertFalse(resp_force.get_json()["login_cached"])
            self.assertEqual(login_calls, 2)

            logout_resp = self.client.post("/api/logout")
            self.assertEqual(logout_resp.status_code, 200)

            resp_after_logout = self.client.get("/api/status")
            self.assertEqual(resp_after_logout.status_code, 200)
            self.assertFalse(resp_after_logout.get_json()["login_cached"])
            self.assertEqual(login_calls, 3)

    def test_status_returns_cached_when_task_busy(self) -> None:
        login_calls = 0

        def fake_mcp_call(method: str, path: str, **kwargs):
            nonlocal login_calls
            if path == "/health":
                return {"success": True, "data": {"version": "test-v1"}}
            if path == "/api/v1/login/status":
                login_calls += 1
                return {"success": True, "data": {"is_logged_in": True, "username": "测试账号"}}
            raise AssertionError(f"unexpected mcp_call: {method} {path}")

        with patch("app.mcp_call", side_effect=fake_mcp_call), patch(
            "app.collection_enabled", return_value=False
        ):
            first = self.client.get("/api/status")
            self.assertEqual(first.status_code, 200)
            self.assertEqual(login_calls, 1)

            with workbench_app.try_platform_task("关键词采集"):
                busy_resp = self.client.get("/api/status?force=1")
                self.assertEqual(busy_resp.status_code, 200)
                data = busy_resp.get_json()
                self.assertTrue(data["ok"])
                self.assertTrue(data["busy"])
                self.assertTrue(data["login_cached"])
                self.assertTrue(data["login"]["is_logged_in"])
                self.assertEqual(data["collection"]["active_task"], "关键词采集")
            self.assertEqual(login_calls, 1)

    def test_manual_endpoints_return_409_when_busy(self) -> None:
        with workbench_app.try_platform_task("自动采集"):
            endpoints = [
                ("/api/search", {"keyword": "测试"}),
                ("/api/accounts/1/refresh", None),
                ("/api/notes/1/refresh", None),
                ("/api/accounts/refresh-all", None),
                ("/api/notes/refresh-all", None),
            ]
            for path, body in endpoints:
                with self.subTest(path=path):
                    resp = self.client.post(path, json=body)
                    self.assertEqual(resp.status_code, 409)
                    payload = resp.get_json()
                    self.assertFalse(payload["ok"])
                    self.assertIn("正在执行自动采集，请稍候", payload["error"])


if __name__ == "__main__":
    unittest.main()
