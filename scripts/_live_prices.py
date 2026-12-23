"""Model prices and limits read LIVE from the cremi CLI at run time (0 credits). The repo keeps no copy of the price
table (boundary rule, 2026-11-28): the source of truth is the `@cremi_ai/cli` package and https://cremi.ai/llms.txt.

  images — `cremi --json --quiet tools` -> description of the `generate_image` tool, its "Models" block (the image
           CLI has no `--quote` yet; the current server has no `list_models`, so `cremi models --type image` is empty)
  video  — `cremi --json --quiet run list_video_models`

cremi cannot be called / output cannot be read => returns {} or None; the caller decides (the money gate stops, an
estimating script leaves the field empty).
"""
import functools
import json
import re
import subprocess

try:
    from _cremi_argv import substitute_cremi
except ImportError:  # run from somewhere without scripts/ on sys.path
    def substitute_cremi(a):
        return list(a)


def _run(args, timeout=60):
    try:
        p = subprocess.run(substitute_cremi(["cremi", "--json", "--quiet", *args]), capture_output=True, text=True,
                           timeout=timeout)
    except (OSError, subprocess.TimeoutExpired, SystemExit):
        return None
    if p.returncode != 0:
        return None
    try:
        return json.loads(p.stdout)
    except ValueError:
        return None


def _numbers(s):
    return {k.upper(): int(v) for k, v in re.findall(r"(\w+)=(\d+)", s)}


def parse_image_price_table(description):
    """generate_image tool description -> {model: {"*": n} | {"1K": n, …} | {"low": {"1K": n, …}, …}}."""
    table, cur = {}, None
    for line in (description or "").splitlines():
        m = re.match(r"\s+- (\S+) — (.*)", line)
        if m:
            name, rest = m.groups()
            cur = None
            if "by quality" in rest:
                cur = table.setdefault(name, {})
            elif "=" in rest.split("credits")[0]:
                table[name] = _numbers(rest.split("credits")[0])
            else:
                n = re.match(r"(\d+) credits", rest)
                if n:
                    table[name] = {"*": int(n.group(1))}
            continue
        q = re.match(r"\s+(low|medium|high|xhigh|max)\b[^:]*:\s*(.*)", line)
        if cur is not None and q:
            cur[q.group(1)] = _numbers(q.group(2))
        elif cur is not None and line.strip() and not line.startswith("        "):
            cur = None
    return table


@functools.lru_cache(maxsize=1)
def image_price_table():
    d = _run(["tools"])
    tools = d.get("tools") if isinstance(d, dict) else d
    for t in tools or []:
        if isinstance(t, dict) and t.get("name") == "generate_image":
            return parse_image_price_table(t.get("description"))
    return {}


def image_price(model, res="1K", quality=None, table=None):
    g = (image_price_table() if table is None else table).get(model)
    if not g:
        return None
    r = (res or "1K").upper()
    if "*" in g:
        return g["*"]
    if r in g:
        return g[r]
    q = g.get(quality or "medium")
    return q.get(r) if isinstance(q, dict) else None


def parse_video_price_table(texts):
    """Text returned by list_video_models -> {model: {base_s, price, durations: [lo, hi], max_images, end_image}}."""
    out = {}
    for line in "\n".join(texts or []).splitlines():
        m = re.match(r"\s+- (\S+) — (\d+) credits for (\d+)s, (.*)", line)
        if not m:
            continue
        name, base, secs, rest = m.groups()
        r = re.search(r"resolutions \(credits for \d+s\): ([^;]+);", rest)
        price = dict(x.split("=") for x in r.group(1).split(", ")) if r else {rest.split(",")[0]: base}
        dur = [int(x) for x in re.findall(r"\d+", (re.search(r"durations: ([\d, ]+)", rest) or [None, ""])[1])]
        img = re.search(r"images<=(\d+)", rest)
        out[name] = {"base_s": int(secs), "price": {k: int(v) for k, v in price.items()},
                     "durations": [min(dur), max(dur)] if dur else None,
                     "max_images": int(img.group(1)) if img else None, "end_image": "end_image_url" in rest}
    return out


@functools.lru_cache(maxsize=1)
def video_price_table():
    d = _run(["run", "list_video_models"])
    return parse_video_price_table(d.get("texts") if isinstance(d, dict) else None)


def estimate_video(model, res, seconds, table=None):
    """Credits estimated ~linearly per second from the live price; None when unreadable. The real price is `--quote`."""
    v = (video_price_table() if table is None else table).get(model)
    if not v or res not in v["price"]:
        return None
    return round(v["price"][res] * seconds / v["base_s"])
