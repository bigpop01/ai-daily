"""Decide what is still needed after the shared workflow acquires the daily lock."""
from datetime import datetime, time
import json
import os
import re
from urllib.request import Request, urlopen

from .update import BEIJING, ROOT, clock, read, schedule


def pages_file(repo, name):
    owner, project = repo.split("/")
    if not all(re.fullmatch(r"[a-zA-Z0-9_.-]+", part) for part in (owner, project)):
        raise ValueError("Invalid repository name")
    url = f"https://{owner.lower()}.github.io/{project}/data/{name}"
    req = Request(url + "?check=" + os.environ.get("GITHUB_RUN_ID", "manual"),
                  headers={"Cache-Control": "no-cache", "User-Agent": "AI-Daily-Pages-Check"})
    with urlopen(req, timeout=10) as response:
        if response.status != 200 or not response.geturl().startswith(url + "?"):
            raise ValueError("Unexpected Pages response")
        return json.loads(response.read(4 * 1024 * 1024))


def plan(now, at, status, edition, online, force=False):
    """Never generate a second issue to repair a failed Pages deployment."""
    now = now.astimezone(BEIJING)
    due = datetime.combine(now.date(), time.fromisoformat(at), tzinfo=BEIJING)
    if force:
        return "refresh", "手动要求重新抓取"
    if now < due:
        return "skip", "尚未到今天的更新时间"
    updated = datetime.fromisoformat(edition["updatedAt"])
    if not due <= updated <= now:
        # This also retries a quiet/error check while today's edition is absent.
        return "refresh", "本日尚未出刊，执行抓取"
    try:
        if online("latest.json") != edition:
            return "republish", "已生成本期，线上简报未同步"
        if online("status.json") != status:
            return "republish", "已生成本期，线上日志未同步"
    except Exception as exc:
        return "republish", f"无法确认网页状态（{type(exc).__name__}），重发已有内容"
    return "skip", "今天的简报和更新日志均已上线"


def main():
    data = ROOT / "site/data"
    action, reason = plan(clock(), schedule(ROOT), read(data / "status.json"),
                          read(data / "latest.json"),
                          lambda name: pages_file(os.environ["GITHUB_REPOSITORY"], name),
                          force=os.getenv("FORCE_REFRESH") == "true")
    print(f"{action} | {reason}")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        print(f"publish={'false' if action == 'skip' else 'true'}", file=out)
        print(f"refresh={'true' if action == 'refresh' else 'false'}", file=out)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print(f"### {clock():%Y-%m-%d %H:%M} 北京时间\n\n{reason}。", file=summary)


if __name__ == "__main__":
    main()
