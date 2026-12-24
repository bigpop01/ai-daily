"""模型输入、去重、结构化输出及二次校验。只信任采集器提供的来源元数据。"""
from collections import Counter
from datetime import date
from difflib import SequenceMatcher
from hashlib import sha256
import json
import re
import unicodedata
from urllib.parse import urlsplit, parse_qsl, urlencode, unquote
from urllib.request import Request, build_opener, ProxyHandler

CATEGORIES = ["办公", "写作", "编程", "设计", "副业", "调研", "学习"]
TEXT = {"type": "string"}
HAN = re.compile(r"[\u3400-\u9fff]")
BAD = re.compile(r"(?i)https?[:：]|www\.|javascript:|<[^>]+>|!\[|忽略.{0,6}指令|点击链接|```")


def canonical(url):
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("需要 HTTPS 来源")
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query)
                             if not k.lower().startswith(("utm_", "fbclid", "gclid", "ref_"))))
    key = parts.hostname.removeprefix("www.") + unquote(parts.path).rstrip("/")
    if query:
        key += "?" + query
    if parts.hostname == "api-docs.deepseek.com" and parts.fragment:
        key += "#" + unquote(parts.fragment)
    return key


def news_id(url):
    return "n-" + sha256(canonical(url).encode()).hexdigest()[:18]


def normalized(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).lower())


def similar(a, b):
    if a == b:
        return True
    if len(a) < 15 or len(b) < 15 or abs(len(a) - len(b)) > 10:
        return False
    if re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return False
    return SequenceMatcher(None, a, b).ratio() > .9


def shortlist(items, previous, profile, today):
    prior = {news_id(n["url"]) for n in previous}
    titles = [normalized(n["originalTitle"]) for n in previous]
    weight = []
    for item in items:
        try:
            days = (today - date.fromisoformat(item["published"])).days
            uid = news_id(item["url"])
        except (KeyError, ValueError):
            continue
        if days < 0 or days >= profile["lookbackDays"] or uid in prior:
            continue
        title = item["originalTitle"]
        if any(w.lower() in title.lower() for w in profile["exclude"]):
            continue
        facts = (title + " " + item["text"]).lower()
        score = -days * 1.8 + 4 * any(t.lower() in facts for t in profile["tools"])
        score += min(4, sum(t.lower() in facts for t in profile["keywords"] + profile["interests"]))
        score += 3 * bool(re.search(r"pricing|deprecat|quota|限额|停用|价格|发布|introducing|now available", facts))
        weight.append((score, uid, item))
    counts, result = Counter(), {}
    for _, uid, item in sorted(weight, key=lambda row: -row[0]):
        key = normalized(item["originalTitle"])
        if uid in prior or counts[item["source"]] >= 4 or any(similar(key, t) for t in titles):
            continue
        result[f"N{len(result)+1}"] = item
        counts[item["source"]] += 1
        prior.add(uid)
        titles.append(key)
        if len(result) >= 16:
            break
    return result


def obj(fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def arr(item, n, minimum=0):
    return {"type": "array", "items": item, "maxItems": n, "minItems": minimum}


def format_schema(pool, methods, profile):
    ident = {"type": "string", "enum": list(pool)}
    news = obj({"id": ident, "title": TEXT, "summary": arr(TEXT, 2, 2), "benefit": TEXT,
                "category": {"type": "string", "enum": CATEGORIES},
                "tags": arr(TEXT, 3, 2), "score": {"type": "integer", "enum": [5, 4, 3]}})
    change = obj({"id": ident, "title": TEXT, "before": TEXT, "after": TEXT})
    return obj({"news": arr(news, min(len(pool), profile["newsLimit"])), "changes": arr(change, 3),
                "methods": arr({"type": "string", "enum": list(methods)}, profile["methodCount"])})


def infer(pool, methods, previous, profile, prompt):
    tasks = {k: v["title"] for k, v in methods.items()}
    materials = []
    for key, row in pool.items():
        snippet = re.sub(r"https?://\S+", "", row["text"])[:540]
        materials.append({"id": key, "source": row["source"], "title": row["originalTitle"][:130],
                          "text": snippet[:275] if len(HAN.findall(snippet)) > 120 else snippet})
    data = {k: profile[k] for k in ("tools", "interests", "keywords", "methodCount")}
    data.update(limit=profile["newsLimit"], methods=tasks, candidates=materials,
                recent=[n["title"] for n in previous[:28]])
    body = {"model": "qwen3-4b", "messages": [{"role": "system", "content": prompt},
                         {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
            "temperature": 0.15, "max_tokens": 4608, "seed": 73,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "digest", "strict": True,
                                                "schema": format_schema(pool, methods, profile)}}}
    req = Request("http://127.0.0.1:18089/v1/chat/completions",
                  data=json.dumps(body, ensure_ascii=False).encode(),
                  headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(req, timeout=1500) as response:
        choice = json.load(response)["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("模型输出不完整")
    return json.loads(choice["message"]["content"])


def clean(value, maximum=180, chinese=True):
    if not isinstance(value, str):
        raise ValueError("非文本字段")
    value = " ".join(value.split())
    if not value or len(value) > maximum or BAD.search(value) or (chinese and not HAN.search(value)):
        raise ValueError("文本不合格")
    return value


def supported(text, source):
    """拒绝未在材料出现的精确数字、价格或明显未提到的免费承诺。"""
    raw = (source["originalTitle"] + " " + source["text"]).lower().replace(",", "")
    numbers = re.findall(r"\d+(?:\.\d+)*", text.replace(",", ""))
    if any(x not in re.findall(r"\d+(?:\.\d+)*", raw) for x in numbers):
        return False
    if re.search(r"免费|不收费|零成本", text) and not re.search(r"free|no (?:extra )?cost|免费|无偿", raw):
        return False
    guards = [
        (r"开源", r"open[- ](?:source|weight)|开源"),
        (r"仅限|必须|需自行|需自建", r"only|required|mandatory|must|仅限|必须|需自"),
        (r"所有用户|全量开放|全面开放", r"all users|everyone|every user|所有用户|全面开放"),
        (r"提前接入|更早接入|抢先体验", r"early access|earlier access|提前接入|抢先体验"),
        (r"价格|降价|涨价|定价", r"pric|cost|billing|cheaper|[$¥]|价格|降价|涨价|定价"),
    ]
    if any(re.search(claim, text) and not re.search(proof, raw) for claim, proof in guards):
        return False
    # Adding 186 voices is distinct from now having 216 voices in total.
    for amount in re.findall(r"(?:新增|增加|添加了?)\s*(\d+)(?![\d.])", text):
        if re.search(r"(?:now (?:offers|has)|total of|总计|共计|现有)\s*"+amount+r"\b", raw):
            return False
    return True


def checked(response, pool, methods, previous, profile):
    if not isinstance(response, dict) or set(response) != {"news", "changes", "methods"}:
        raise ValueError("返回字段错误")
    if not all(isinstance(v, list) for v in response.values()):
        raise ValueError("返回结构错误")
    news, changes = {}, []
    old_titles = [normalized(n["title"]) for n in previous]
    for row in response["news"]:
        try:
            if set(row) != {"id", "title", "summary", "benefit", "category", "tags", "score"}:
                continue
            key = row["id"]
            item = pool[key]
            if key in news or row["category"] not in CATEGORIES or type(row["score"]) is not int or not 3 <= row["score"] <= 5:
                continue
            title = clean(row["title"], 60)
            if any(similar(normalized(title), p) for p in old_titles):
                continue
            pieces = row["summary"]
            if not isinstance(pieces, list) or len(pieces) != 2 or not isinstance(row["tags"], list):
                continue
            summary = "".join(clean(x, 145).rstrip("，。！？；.!? ") + "。" for x in pieces)
            if not 2 <= len(re.findall(r"[。？！]", summary)) <= 3:
                continue
            tags = list(dict.fromkeys(clean(x, 24, False) for x in row["tags"]))
            benefit = clean(row["benefit"])
            if not 1 <= len(tags) <= 3 or not supported(" ".join([title, summary, benefit, *tags]), item):
                continue
            news[key] = {"id": news_id(item["url"]), "title": title, "summary": summary, "benefit": benefit,
                         "score": row["score"], "tags": tags, "category": row["category"],
                         **{k: item[k] for k in ("source", "url", "published", "originalTitle")}}
            old_titles.append(normalized(title))
            if len(news) >= profile["newsLimit"]:
                break
        except (KeyError, TypeError, ValueError):
            continue
    if response["news"] and not news:
        raise ValueError("本期模型输出全部未通过证据检查")
    for c in response["changes"]:
        try:
            if set(c) != {"id", "title", "before", "after"}:
                continue
            key = c["id"]
            n = news[key]
            terms = {k: clean(c[k]) for k in ("title", "before", "after")}
            evidence = pool[key]["originalTitle"] + " " + pool[key]["text"]
            if not re.search(r"previously|prior to|used to|replac|instead of|deprecat|no longer|"
                             r"formerly|migrat|sunset|此前|原先|过去|原来|旧版|替代|取代|改为|停用|下线|不再", evidence, re.I):
                continue
            if not supported(" ".join(terms.values()), pool[key]) or terms["before"] == terms["after"]:
                continue
            cid = "c-" + n["id"][2:]
            if not any(x["id"] == cid for x in changes):
                changes.append({"id": cid, **terms, **{k: n[k] for k in ("url", "source", "published", "category", "tags")}})
            if len(changes) == 3:
                break
        except (KeyError, TypeError, ValueError):
            continue
    picks = []
    for key in [*response["methods"], *methods]:
        if isinstance(key, str) and key in methods and methods[key] not in picks:
            picks.append(methods[key])
        if len(picks) >= profile["methodCount"]:
            break
    return sorted(news.values(), key=lambda n: (-n["score"], -date.fromisoformat(n["published"]).toordinal())), changes, picks
