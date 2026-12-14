# Renews data.json. Runs in Composio's workbench, which supplies run_composio_tool.
# YT is the text of YouTube's answers; the caller sets it before running this. Reads the accounts only.
import json, base64
from datetime import datetime, timezone, timedelta
IG, YA, GH = "instagram_yale-awd", "youtube_fell-marko", "github_cered-arzan"
REPO = {"owner": "masteroncube-blip", "repo": "quiet-lamp-stats"}
WHO = {"name": "Quiet Lamp", "email": "354308124+masteroncube-blip@users.noreply.github.com"}
now = datetime.now(timezone.utc); at = now.strftime("%Y-%m-%dT%H:%M:%SZ"); notes = []

def call(slug, args, acc):
    try:
        r, e = run_composio_tool(slug, args, account=acc)
        return None if e or not r or r.get("error") else r.get("data")
    except Exception:
        return None
def num(v):
    try: return float(v) if "." in str(v) else int(v)
    except Exception: return None
def title(t): return " ".join(str(t or "").split("#")[0].split())[:140]
def when(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

got = call("GITHUB_GET_REPOSITORY_CONTENT", {**REPO, "path": "data.json"}, GH)
D = json.loads(base64.b64decode(got["content"]["content"]))
point = {"at": at, "ig": None, "yt": None}

# Instagram
u = call("INSTAGRAM_GET_USER_INFO", {"ig_user_id": "me", "fields": "username,followers_count"}, IG) or {}
m = call("INSTAGRAM_GET_IG_USER_MEDIA", {"ig_user_id": "me", "limit": 50, "fields": "id,caption,media_product_type,timestamp,permalink,like_count,comments_count,insights.metric(views,reach,saved,shares,ig_reels_avg_watch_time,reels_skip_rate){name,values}"}, IG) or {}
items = []
for x in m.get("data") or []:
    if x.get("media_product_type") != "REELS": continue
    g = {i["name"]: num((i.get("values") or [{}])[0].get("value")) for i in (x.get("insights") or {}).get("data", [])}
    w = g.get("ig_reels_avg_watch_time")
    items.append({"id": str(x["id"]), "title": title(x.get("caption")), "url": x.get("permalink", ""), "at": x["timestamp"].replace("+0000", "Z"), "views": g.get("views"), "reach": g.get("reach"), "likes": num(x.get("like_count")), "comments": num(x.get("comments_count")), "shares": g.get("shares"), "saves": g.get("saved"), "watch": w / 1000 if w else None, "skip": g.get("reels_skip_rate") if w else None})
if items and any(i["views"] is not None for i in items):
    s = num(u.get("followers_count"))
    D["ig"] = {"at": at, "people": s if s is not None else D["ig"]["people"], "items": items}
    point["ig"] = {"s": s, "v": {i["id"]: i["views"] for i in items if i["views"] is not None}}
else: notes.append("Instagram did not answer")

# YouTube: several JSON answers, one after another
parts, dec, t, i = [], json.JSONDecoder(), globals().get("YT") or "", 0
while (i := t.find("{", i)) >= 0:
    try: o, i = dec.raw_decode(t, i); parts.append(o)
    except ValueError: i += 1
rows = [r for p in parts for r in p.get("items") or []]
subs = next((num(r["statistics"]["subscriberCount"]) for r in rows if "subscriberCount" in r.get("statistics", {})), None)
vids = [r for r in rows if "viewCount" in r.get("statistics", {}) and r.get("snippet") and r.get("status")]
if not vids:
    b = call("YOUTUBE_GET_VIDEO_DETAILS_BATCH", {"id": [x["id"] for x in D["yt"]["items"]], "parts": ["snippet", "statistics", "status"]}, YA) or {}
    vids = b.get("items") or []
    c = call("YOUTUBE_LIST_CHANNELS", {"id": "UCrM2TIGS0siyKrrAH7Awk7A", "part": "statistics"}, YA) or {}
    subs = num(((c.get("items") or [{}])[0].get("statistics") or {}).get("subscriberCount"))
pct = D["more"]["yt"].get("pct") or {}
yt = [{"id": r["id"], "title": title(r["snippet"]["title"]), "at": r["snippet"]["publishedAt"], "views": num(r["statistics"].get("viewCount")), "likes": num(r["statistics"].get("likeCount")), "comments": num(r["statistics"].get("commentCount")), "pct": pct.get(r["id"])} for r in vids if (r.get("status") or {}).get("privacyStatus") == "public"]
if yt:
    D["yt"] = {"at": at, "people": subs if subs is not None else D["yt"]["people"], "items": yt}
    point["yt"] = {"s": subs, "v": {r["id"]: r["views"] for r in yt}}
else: notes.append("YouTube did not answer")

# Every reading for 3 days, then one each 6 hours
if point["ig"] or point["yt"]:
    keep, last = [], None
    for p in sorted(D["auto"] + [point], key=lambda p: p["at"]):
        old = when(p["at"]) < now - timedelta(days=3)
        if old and last and when(p["at"]) - last < timedelta(hours=5, minutes=30): continue
        keep.append(p); last = when(p["at"])
    D["auto"] = keep

# Daily numbers and audience, every 3 hours
if now - when(D["more"]["ig"]["at"]) > timedelta(hours=2, minutes=45):
    days = D["more"]["ig"]["days"]; hit = False
    for n in range(3):
        d = (now - timedelta(hours=8, days=n)).strftime("%Y-%m-%d"); a = int(when(d + "T06:00:00Z").timestamp())
        r = call("INSTAGRAM_GET_USER_INSIGHTS", {"metric": ["views", "reach", "total_interactions", "profile_views"], "period": "day", "metric_type": "total_value", "since": str(a), "until": str(a + 14400)}, IG) or {}
        g = {k["name"]: num((k.get("total_value") or {}).get("value")) for k in r.get("data") or []}
        if g: days[d] = {"views": g.get("views") or 0, "reach": g.get("reach") or 0, "inter": g.get("total_interactions") or 0, "visits": g.get("profile_views") or 0}; hit = True
    if hit: D["more"]["ig"]["at"] = at
    base = {"ids": "channel==MINE", "startDate": (now - timedelta(days=28)).strftime("%Y-%m-%d"), "endDate": now.strftime("%Y-%m-%d")}
    q = lambda **k: (call("YOUTUBE_QUERY_ANALYTICS", {**base, **k}, YA) or {}).get("rows")
    M = D["more"]["yt"]
    if r := q(metrics="views,estimatedMinutesWatched,subscribersGained", dimensions="day", sort="day"): M["days"] = {k[0]: {"views": k[1], "min": k[2], "subs": k[3]} for k in r}; M["at"] = at
    if r := q(metrics="views", dimensions="country", sort="-views", maxResults=10): M["countries"] = [[k[0], k[1]] for k in r]
    if r := q(metrics="viewerPercentage", dimensions="ageGroup,gender"): M["ages"] = r
    if r := q(metrics="views,averageViewPercentage", dimensions="video", sort="-views", maxResults=50): M["pct"] = {k[0]: k[2] for k in r if k[1] >= 100}

if point["ig"] or point["yt"]:
    r, e = run_composio_tool("GITHUB_COMMIT_MULTIPLE_FILES", {**REPO, "branch": "main", "message": "New numbers " + at, "author": WHO, "committer": WHO, "upserts": [{"path": "data.json", "content": json.dumps(D, ensure_ascii=False, separators=(",", ":")), "encoding": "utf-8"}]}, account=GH)
    bad = e or (r or {}).get("error")
    print("FAILED to save the website: " + str(bad) if bad else "Website saved " + at, "| Instagram", D["ig"]["people"], len(items), "shorts | YouTube", D["yt"]["people"], len(yt), "shorts |", "; ".join(notes) or "no problems")
else: print("Nothing saved:", "; ".join(notes))
