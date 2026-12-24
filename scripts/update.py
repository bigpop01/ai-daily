"""在仓库根目录执行 python -m scripts.update。只发布已校验的新内容。"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import traceback
import subprocess
from . import editor, sources

ROOT = Path(__file__).resolve().parents[1]
BEIJING = timezone(timedelta(hours=8))


def clock():
    return datetime.now(BEIJING).replace(microsecond=0)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def schedule(root):
    raw = (root / ".github/workflows/daily.yml").read_text(encoding="utf-8")
    m = re.search(r"cron:\s*['" + '"' + r"](\d+) (\d+) \* \* \*", raw)
    if not m or int(m[1]) >= 60 or int(m[2]) >= 24:
        raise ValueError("首个 cron 应为每天固定时分的 UTC 时间")
    return f"{(int(m[2])+8)%24:02}:{int(m[1]):02}"


def configs(root):
    cfg = root / "config"
    profile, library = read(cfg / "profile.json"), read(cfg / "methods.json")
    for name, lo, hi in (("newsLimit", 5, 10), ("methodCount", 3, 5), ("lookbackDays", 1, 60)):
        if type(profile[name]) is not int or not lo <= profile[name] <= hi:
            raise ValueError(f"{name} 范围应为 {lo} 至 {hi}")
    for name in ("tools", "interests", "keywords", "exclude"):
        if not isinstance(profile[name], list) or not all(isinstance(v, str) and v.strip() for v in profile[name]):
            raise ValueError("配置应为非空字符串组成的数组")
    if len({m["id"] for m in library}) != len(library) or len(library) < profile["methodCount"]:
        raise ValueError("模板太少或编号重复")
    for m in library:
        if not (m["id"].startswith("m-") and m["title"] and m["problem"] and m["prompt"]
                and len(m["steps"]) >= 2 and m["tools"] and m["tags"] and m["category"]):
            raise ValueError("工作流缺少必要字段")
        datetime.strptime(m["updated"], "%Y-%m-%d")
    return profile, library, read(cfg / "sources.json"), (cfg / "prompt.txt").read_text(encoding="utf-8")


def run_model(*args):
    from .engine import start_engine
    # The child server only processes public snippets. Don't give it repository credentials.
    os.environ.pop("GITHUB_TOKEN", None)
    proc = start_engine()
    try:
        return editor.infer(*args)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def archive(data, issue):
    filename = datetime.fromisoformat(issue["updatedAt"]).strftime("%Y%m%d-%H%M%S.json")
    path = data / "archive" / filename
    if path.exists():
        raise ValueError("已有相同时间的归档")
    write(path, issue)
    write(data / "latest.json", issue)
    return {"file": filename, "at": issue["updatedAt"], "count": len(issue["news"])}


def update(root=ROOT, fetch=sources.fetch_all, generate=run_model, now=clock):
    data = root / "site/data"
    state_file = data / "status.json"
    status = read(state_file) if state_file.exists() else {"attempts": [], "issues": []}
    start = now()
    logs, raw, pool = [], [], {}
    stage = "读取配置"
    state, added = "error", 0
    try:
        status["schedule"] = schedule(root)
        profile, library, feeds, prompt = configs(root)
        write(data / "library.json", library)
        stage = "下载信息源"
        raw, logs = fetch(feeds, start)
        if not any(x["status"] == "ok" for x in logs):
            raise ValueError("所有信息源都暂时不可用")
        stage = "读取归档"
        prior, used = [], set()
        for index, ref in enumerate(status["issues"]):
            if index >= 2 and (start - datetime.fromisoformat(ref["at"])).days > 65:
                break
            if not re.fullmatch(r"\d{8}-\d{6}\.json", ref["file"]):
                raise ValueError("归档索引异常")
            old = read(data / "archive" / ref["file"])
            prior.extend(old["news"])
            if index < 2:
                used.update(m["id"] for m in old["methods"])
        pool = editor.shortlist(raw, prior, profile, start.date())
        news = []
        if pool:
            # Prefer categories the reader follows. Avoid repeating the previous two selections.
            fresh = [m for m in library if m["id"] not in used]
            choices = fresh if len(fresh) >= profile["methodCount"] else library
            choices = sorted(choices, key=lambda m: m["category"] not in profile["interests"])
            methods = {f"M{i}": m for i, m in enumerate(choices, 1)}
            stage = "启动或调用中文模型"
            response = generate(pool, methods, prior, profile, prompt)
            stage = "校验模型输出"
            news, changes, picks = editor.checked(response, pool, methods, prior, profile)
        if news:
            stage = "保存新一期"
            issue = {"updatedAt": now().isoformat(), "origin": "automatic",
                     "news": news, "methods": picks, "changes": changes}
            ref = archive(data, issue)
            status["issues"].insert(0, ref)
            added = len(news)
            message = f"新增 {added} 条动态、{len(picks)} 条方法、{len(changes)} 条变化。"
            if added < 5:
                message += "通过筛选的动态不足 5 条，按实际条数发布。"
        else:
            message = "暂无通过筛选的新动态，继续显示上期。"
        failed = sum(s["status"] != "ok" for s in logs)
        state = "partial" if failed else ("ok" if added else "quiet")
        if failed:
            message += f" 已跳过 {failed} 个异常源。"
    except Exception as exc:
        message = f"{stage}失败（{type(exc).__name__}），已保留上期。请查看 Actions 日志。"
        traceback.print_exc()
    record = {"checkedAt": now().isoformat(), "state": state, "message": message,
              "fetched": len(raw), "candidates": len(pool), "added": added,
              "ok": sum(x["status"] == "ok" for x in logs), "total": len(logs)}
    status["sources"] = logs
    status["attempts"] = [record, *status["attempts"]][:30]
    write(state_file, status)
    print(json.dumps(record, ensure_ascii=False))
    return state


if __name__ == "__main__":
    outcome = update()
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            print("state=" + outcome, file=f)
    if outcome == "error":
        if not os.getenv("GITHUB_ACTIONS"):
            raise SystemExit(1)
        print("::warning::本期失败，将发布异常状态并保留上次成功内容。")
