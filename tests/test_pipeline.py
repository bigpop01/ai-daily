"""Offline tests. All configuration, news, archives and model responses are local fixtures."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from scripts import editor, update


def story(i=1, **overrides):
    return {
        "source": "Example", "url": f"https://example.org/export/{i}",
        "published": "2026-03-05", "originalTitle": f"Document export version {i}",
        "text": "Export the selected documents together instead of saving each separately.",
        **overrides,
    }


def article(i=1, **overrides):
    return {
        "id": f"N{i}", "title": f"文档导出工具第 {i} 版",
        "summary": ["用户可以同时导出选中的文档。", "无需逐份另存"],
        "benefit": "整理会议附件时可以一起导出。", "score": 4,
        "category": "办公", "tags": ["工具", "效率"], **overrides,
    }


def response(*articles):
    return {
        "news": list(articles),
        "changes": [{"id": "N1", "title": "批量导出", "before": "逐份另存", "after": "选中后一起导出"}],
        "methods": ["M2", "M2", "unknown", "M1"],
    }


class TestPipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "site/data"
        self.at = datetime(2026, 3, 5, 8, 12, tzinfo=update.BEIJING)
        self.workflow = self.root / ".github/workflows/daily.yml"
        self.workflow.parent.mkdir(parents=True)
        self.workflow.write_text("on:\n  schedule:\n    - cron: '0 0 * * *'\n", encoding="utf-8")
        self.profile = {
            "newsLimit": 5, "methodCount": 3, "lookbackDays": 7, "tools": ["Gemini"],
            "interests": ["办公"], "keywords": ["Excel"], "exclude": ["融资", "funding"],
        }
        self.library = [
            {"id": f"m-template-{i}", "category": "办公" if i % 2 else "写作",
             "title": f"测试工作流 {i}", "tags": ["效率"], "problem": "整理会议笔记",
             "steps": ["粘贴原始笔记", "核对原话", "导出问答表"], "prompt": "请整理【笔记】。",
             "tools": ["文本对话"], "updated": "2026-03-01"}
            for i in range(9)
        ]
        self.feeds = [{"name": "Example", "type": "rss", "url": "https://example.org/feed"}]
        cfg = self.root / "config"
        cfg.mkdir()
        for name, value in (("profile", self.profile), ("methods", self.library), ("sources", self.feeds)):
            (cfg / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")
        (cfg / "prompt.txt").write_text("只输出 JSON。", encoding="utf-8")
        self.rows = [story()]
        self.logs = [{"name": "Example", "status": "ok", "count": 1, "message": "成功"}]
        self.fetch = Mock(return_value=(self.rows, self.logs))
        self.model = Mock(return_value=response(article()))

    def refresh(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            result = update.update(root=self.root, fetch=self.fetch, generate=self.model,
                                   now=lambda: self.at)
        self.status = json.loads((self.data / "status.json").read_text(encoding="utf-8"))
        self.attempt = self.status["attempts"][0]
        self.assertEqual(result, self.attempt["state"])
        self.assertEqual(self.attempt["checkedAt"], self.at.isoformat())
        return result

    def first_issue(self):
        self.assertEqual(self.refresh(), "ok", self.attempt)
        self.model.reset_mock()
        self.at += timedelta(days=1)
        return (self.data / "latest.json").read_bytes()

    def assert_preserved(self, snapshot):
        self.assertEqual((self.data / "latest.json").read_bytes(), snapshot)
        self.assertEqual(self.attempt["added"], 0)
        self.assertEqual(len(self.status["issues"]), 1)
        files = list((self.data / "archive").glob("*.json"))
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].read_bytes(), snapshot)

    def test_first_publication_and_archive(self):
        self.assertEqual(self.refresh(), "ok")
        self.fetch.assert_called_once_with(self.feeds, self.at)
        self.model.assert_called_once()
        issue = json.loads((self.data / "latest.json").read_bytes())
        self.assertEqual(issue["updatedAt"], self.at.isoformat())
        self.assertEqual(self.status["schedule"], "08:00")
        ref, = self.status["issues"]
        self.assertEqual(ref["at"], issue["updatedAt"])
        self.assertEqual(ref["count"], 1)
        self.assertEqual(json.loads((self.data / "archive" / ref["file"]).read_bytes()), issue)
        self.assertEqual(json.loads((self.data / "library.json").read_bytes()), self.library)
        self.assertFalse(list(self.data.rglob("*.tmp")))
        self.assertEqual(self.attempt["added"], 1)
        item, = issue["news"]
        for field in ("source", "url", "published", "originalTitle"):
            self.assertEqual(item[field], self.rows[0][field])
        self.assertEqual(item["summary"], "用户可以同时导出选中的文档。无需逐份另存。")
        self.assertEqual(item["id"], editor.news_id(item["url"]))
        change, = issue["changes"]
        self.assertEqual(change["url"], item["url"])
        self.assertEqual(change["published"], item["published"])
        self.assertEqual([m["id"] for m in issue["methods"]],
                         ["m-template-3", "m-template-1", "m-template-5"])

    def test_three_distinct_issues_and_method_rotation(self):
        for i in range(1, 4):
            self.rows[:] = [story(i, published=self.at.date().isoformat())]
            self.model.return_value = response(article(i, id="N1"))
            self.assertEqual(self.refresh(), "ok", self.attempt)
            self.assertEqual(len(self.model.call_args.args[2]), i - 1)
            self.at += timedelta(days=1)
        editions = [json.loads((self.data / "archive" / ref["file"]).read_bytes())
                    for ref in self.status["issues"]]
        self.assertEqual([issue["news"][0]["url"] for issue in editions],
                         [story(i)["url"] for i in (3, 2, 1)])
        self.assertEqual(len({m["id"] for issue in editions for m in issue["methods"]}), 9)

    def test_repeat_title_or_tracking_link_skips_inference(self):
        snapshot = self.first_issue()
        self.rows[:] = [
            story(2, originalTitle="DOCUMENT export version 1!"),
            story(3, url="https://www.example.org/export/1/?utm_source=reader#top"),
        ]
        self.assertEqual(self.refresh(), "quiet")
        self.assertEqual(self.attempt["fetched"], 2)
        self.assertEqual(self.attempt["candidates"], 0)
        self.model.assert_not_called()
        self.assert_preserved(snapshot)

    def test_model_can_reject_all_without_republishing(self):
        snapshot = self.first_issue()
        self.rows[:] = [story(2)]
        self.model.return_value = {"news": [], "changes": [], "methods": []}
        self.assertEqual(self.refresh(), "quiet")
        self.model.assert_called_once()
        self.assert_preserved(snapshot)

    def test_partial_fetch_publishes_with_log(self):
        self.logs.append({"name": "Other", "status": "error", "count": 0, "message": "超时"})
        self.assertEqual(self.refresh(), "partial")
        self.assertEqual(self.status["sources"], self.logs)
        self.assertEqual((self.attempt["ok"], self.attempt["total"], self.attempt["added"]), (1, 2, 1))
        self.assertTrue((self.data / "latest.json").exists())

    def test_complete_fetch_failure_retains_previous_publication(self):
        snapshot = self.first_issue()
        self.logs[0].update(status="error", count=0, message="超时")
        self.rows.clear()
        self.assertEqual(self.refresh(), "error")
        self.assertEqual(self.status["sources"], self.logs)
        self.model.assert_not_called()
        self.assert_preserved(snapshot)

    def test_invalid_or_failed_model_preserves_data_and_redacts_exception(self):
        snapshot = self.first_issue()
        self.rows[:] = [story(2)]
        for bad in (None, {}, {"news": {}, "changes": [], "methods": []},
                    response(article(2, id="N1", title="文档速度提升 99%")),
                    response(article(2, id="N1", url="https://different.example/path")),
                    response(article(2, id="N1", published="2029-01-01")),
                    TimeoutError("private debug details")):
            with self.subTest(bad=bad):
                self.model.side_effect = [bad]
                self.assertEqual(self.refresh(), "error")
                self.assertNotIn("private debug details", json.dumps(self.status))
                self.assert_preserved(snapshot)
                self.at += timedelta(minutes=1)

    def test_invalid_configuration_stops_before_network(self):
        snapshot = self.first_issue()
        self.fetch.reset_mock()
        self.profile["methodCount"] = 1
        (self.root / "config/profile.json").write_text(json.dumps(self.profile), encoding="utf-8")
        self.assertEqual(self.refresh(), "error")
        self.fetch.assert_not_called()
        self.model.assert_not_called()
        self.assert_preserved(snapshot)

    def test_no_news_bounds_log_without_empty_edition(self):
        self.rows.clear()
        self.logs[0]["count"] = 0
        for _ in range(32):
            self.assertEqual(self.refresh(), "quiet")
            self.at += timedelta(days=1)
        self.assertEqual(len(self.status["attempts"]), 30)
        self.assertEqual(self.status["issues"], [])
        self.assertFalse((self.data / "latest.json").exists())
        self.model.assert_not_called()

    def test_schedule_uses_primary_utc_time(self):
        self.workflow.write_text('  - cron: "30 23 * * *"\n  - cron: "20 0 * * *"\n', encoding="utf-8")
        self.assertEqual(update.schedule(self.root), "07:30")
        self.workflow.write_text("  - cron: '61 0 * * *'", encoding="utf-8")
        with self.assertRaises(ValueError):
            update.schedule(self.root)

    def test_url_identity_and_deepseek_anchor(self):
        self.assertEqual(editor.news_id("https://www.example.org/page/?b=2&utm_term=x&a=1#where"),
                         editor.news_id("https://example.org/page?a=1&b=2"))
        base = "https://api-docs.deepseek.com/updates/"
        self.assertNotEqual(editor.news_id(base + "#one"), editor.news_id(base + "#two"))
        for url in ("http://example.org/feed", "javascript:void(0)", "https://name@example.org/"):
            with self.assertRaises(ValueError):
                editor.news_id(url)

    def test_shortlist_boundaries_noise_duplicates_and_preference(self):
        rows = [
            story(1, published="2026-02-27"), story(2, published="2026-02-26"),
            story(3, published="2026-03-06"), story(4, published="not-a-date"),
            story(5, originalTitle="Funding news"), story(6, originalTitle="融资快报"),
            story(7, url="http://example.org/insecure"), story(8),
            story(9, originalTitle="Gemini Excel export version 9"), story(8),
        ]
        pool = editor.shortlist(rows, [], self.profile, self.at.date())
        self.assertEqual([row["url"] for row in pool.values()], [story(i)["url"] for i in (9, 8, 1)])
        many = [story(i, source=f"Source-{i // 8}") for i in range(48)]
        pool = editor.shortlist(many, [], self.profile, self.at.date())
        self.assertEqual(len(pool), 16)
        self.assertLessEqual(max(Counter(row["source"] for row in pool.values()).values()), 4)

    def test_bad_rows_and_unsupported_changes_do_not_hide_good_news(self):
        pool = {"N1": story(1), "N2": story(2)}
        invalid = [
            {"title": "看这里 https://example.org/none"}, {"title": "<b>新闻</b>"},
            {"score": 6}, {"score": True}, {"benefit": "对所有用户免费"},
            {"benefit": "节省 100 小时"}, {"category": "其他"}, {"tags": []},
            {"summary": ["只写一句"]}, {"summary": ["English only", "第二句"]},
        ]
        data = response(*[article(**bad) for bad in invalid], article(2), article(2), article(9))
        data["changes"].extend([
            {"id": "N2", "title": "新版", "before": "原有办法", "after": "原有办法"},
            {"id": "N2", "title": "新版", "before": "逐份另存", "after": "免费批量导出"},
        ])
        news, changes, _ = editor.checked(data, pool, {}, [], self.profile)
        self.assertEqual([row["url"] for row in news], [story(2)["url"]])
        self.assertEqual(changes, [])

    def test_score_date_order_and_translated_title_deduplication(self):
        pool = {"N1": story(1), "N2": story(2, published="2026-03-04"),
                "N3": story(3), "N4": story(4)}
        data = response(article(1, score=3), article(2, score=5), article(3, score=5),
                        article(4, title="已发布的消息！"))
        news, _, _ = editor.checked(data, pool, {}, [{"title": "已发布的消息"}], self.profile)
        self.assertEqual([row["url"] for row in news], [story(i)["url"] for i in (3, 2, 1)])

    def test_added_count_not_confused_with_total(self):
        src = story(text="We are adding 186 voices. Vids now offers 216 preset voices.")
        self.assertTrue(editor.supported("新增 186 种配音，目前共有 216 种。", src))
        self.assertFalse(editor.supported("新增 216 种配音。", src))
        self.assertFalse(editor.supported("仅限企业客户。", src))
        self.assertFalse(editor.supported("所有用户均可使用。", src))

    def test_change_needs_an_explicit_comparison_in_source(self):
        src = story(text="You can export the selected documents together in one click.")
        news, changes, _ = editor.checked(response(article()), {"N1": src}, {}, [], self.profile)
        self.assertEqual(len(news), 1)
        self.assertFalse(changes)

    @patch.object(editor, "build_opener")
    def test_inference_contract_and_truncated_response(self, opener):
        pool = {"N1": story(text="Only the excerpt should be sent. https://example.org/private")}
        methods = {f"M{i+1}": m for i, m in enumerate(self.library)}
        choice = {"message": {"content": json.dumps(response(article()))}, "finish_reason": "stop"}
        args = (pool, methods, [], self.profile, "只输出 JSON。")
        connection = opener.return_value.open
        connection.return_value = io.BytesIO(json.dumps({"choices": [choice]}).encode())
        self.assertEqual(editor.infer(*args), response(article()))
        request = connection.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertNotIn("https://", body["messages"][1]["content"])
        schema = body["response_format"]["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertFalse(schema["schema"]["additionalProperties"])
        item = schema["schema"]["properties"]["news"]["items"]
        self.assertEqual(item["properties"]["id"]["enum"], ["N1"])
        self.assertNotIn("url", item["properties"])
        self.assertNotIn("published", item["properties"])
        choice["finish_reason"] = "length"
        connection.return_value = io.BytesIO(json.dumps({"choices": [choice]}).encode())
        with self.assertRaises(ValueError):
            editor.infer(*args)


if __name__ == "__main__":
    unittest.main()
