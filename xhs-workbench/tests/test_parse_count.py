from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

import app as workbench_app


def make_redirect_response(status_code: int, location: str = "") -> MagicMock:
    """
    构造模拟的 HTTP 重定向响应对象。
    """
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = {"Location": location} if location else {}
    return resp


class TestParseCount(unittest.TestCase):
    """
    验证数量解析函数在中英文单位与边界输入下与 Go 端保持一致。
    """

    def test_string_cases_match_go(self) -> None:
        cases = [
            ("", 0),
            ("99", 99),
            ("1,234", 1234),
            ("1.2千", 1200),
            ("1.5k", 1500),
            ("1.5K", 1500),
            ("1.2万", 12000),
            ("1.2w", 12000),
            ("1.2W", 12000),
            ("10万+", 100000),
            ("10w+", 100000),
            ("100+", 100),
            ("1.1亿", 110000000),
            ("1.13万", 11300),
            ("赞", 0),
            ("抢首评", 0),
            (" 3 ", 3),
            ("-5", 0),
            ("NaN", 0),
            ("Inf", 0),
        ]
        for raw, want in cases:
            with self.subTest(raw=raw):
                self.assertEqual(workbench_app.parse_count(raw), want)

    def test_python_native_types(self) -> None:
        cases = [
            (None, 0),
            (True, 0),
            (False, 0),
            (128, 128),
            (-3, 0),
            (12.0, 12),
            (float("nan"), 0),
            (float("inf"), 0),
        ]
        for raw, want in cases:
            with self.subTest(raw=raw):
                self.assertEqual(workbench_app.parse_count(raw), want)


class TestResolveShareUrl(unittest.TestCase):
    """
    验证分享短链解析的域名支持与 SSRF 防护。
    """

    def test_xhslink_com_note_share(self) -> None:
        text = "76 测试标题 http://xhslink.com/a/abc123，复制本条信息打开小红书"
        target = "https://www.xiaohongshu.com/discovery/item/66f00112233445566778899a?xsec_token=tok_note"
        with patch("app.requests.get", return_value=make_redirect_response(302, target)) as mock_get:
            parsed = workbench_app.parse_note_share(text)
        self.assertEqual(parsed["feed_id"], "66f00112233445566778899a")
        self.assertEqual(parsed["xsec_token"], "tok_note")
        self.assertEqual(mock_get.call_count, 1)

    def test_xhslink_cn_account_share_with_redirect_path(self) -> None:
        text = "@测试博主 在小红书收获了赞与收藏 https://xhslink.cn/a/xyz789"
        redirect_url = (
            "https://www.xiaohongshu.com/login?"
            "redirectPath=https%3A%2F%2Fwww.xiaohongshu.com%2Fuser%2Fprofile%2F5f1234560000000001000001%3Fxsec_token%3Dtok_acc"
        )
        with patch("app.requests.get", return_value=make_redirect_response(302, redirect_url)) as mock_get:
            parsed = workbench_app.parse_account_share(text)
        self.assertEqual(parsed["user_id"], "5f1234560000000001000001")
        self.assertEqual(parsed["xsec_token"], "tok_acc")
        self.assertEqual(parsed["nickname"], "测试博主")
        self.assertEqual(mock_get.call_count, 1)

    def test_reject_spoofed_domains_without_http_request(self) -> None:
        spoofed_urls = [
            "https://xhslink.cn.example.com/a/abc",
            "https://evil.com/explore/123?xsec_token=abc",
        ]
        for url in spoofed_urls:
            with self.subTest(url=url):
                with patch("app.requests.get") as mock_get:
                    with self.assertRaisesRegex(RuntimeError, "不是小红书链接"):
                        workbench_app.resolve_share_url(url)
                    mock_get.assert_not_called()

    def test_reject_malicious_redirect_to_loopback(self) -> None:
        text = "https://xhslink.com/a/ssrf"
        with patch(
            "app.requests.get",
            return_value=make_redirect_response(302, "http://127.0.0.1:18060/health"),
        ) as mock_get:
            with self.assertRaisesRegex(RuntimeError, "不是小红书链接"):
                workbench_app.resolve_share_url(text)
        self.assertEqual(mock_get.call_count, 1)

    def test_reject_external_redirect_path(self) -> None:
        url = "https://www.xiaohongshu.com/login?redirectPath=https%3A%2F%2Fevil.com%2Fexplore%2F123"
        with patch("app.requests.get") as mock_get:
            with self.assertRaisesRegex(RuntimeError, "不是小红书链接"):
                workbench_app.resolve_share_url(url)
            mock_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
