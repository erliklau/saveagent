"""Deterministic, offline request planning. Never calls an API or publishes replies."""
from dataclasses import dataclass
import re

SAVE_EN = {"save", "save it", "save this", "save video", "save this video",
           "download", "download video", "download this video"}
SAVE_ZH = {"保存", "保存视频", "保存影片", "下载", "下载视频", "下载影片"}
STOP = {"stop", "unsubscribe", "opt out", "停止", "退订", "取消订阅"}


def valid_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9]{1,19}", value))


def command(text, handle):
    """Allow only an explicit mention at the start and a complete known command."""
    if not isinstance(text, str) or not isinstance(handle, str):
        return None
    handle = handle.removeprefix("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", handle):
        return None
    match = re.fullmatch(
        r"\s*@" + re.escape(handle) + r"(?![A-Za-z0-9_])\s*(.*?)\s*[.!?。！？]*\s*",
        text, flags=re.IGNORECASE,
    )
    if not match:
        return None
    phrase = " ".join(match.group(1).casefold().split())
    if phrase in STOP:
        return "stop", "zh" if phrase in {"停止", "退订", "取消订阅"} else "en"
    if phrase in SAVE_EN:
        return "save", "en"
    if phrase in SAVE_ZH:
        return "save", "zh"
    return None


def reply_target(post):
    """Use a single explicit reply reference, never an arbitrary URL or quote."""
    refs = post.get("referenced_posts", post.get("referenced_tweets", []))
    if not isinstance(refs, list):
        return None
    targets = [ref.get("id") for ref in refs if isinstance(ref, dict)
               and ref.get("type") == "replied_to"]
    if len(targets) != 1 or not valid_id(targets[0]) or targets[0] == post.get("id"):
        return None
    return targets[0]


@dataclass(frozen=True)
class Plan:
    request_id: str
    action: str
    language: str
    target_id: str | None = None


def plan_batch(posts, handle, bot_id, *, previously_seen=(), opted_out=()):
    """Propose at most one action per request. The caller owns durable state later."""
    if not valid_id(bot_id):
        raise ValueError("A valid authenticated bot ID is required.")
    seen = set(previously_seen)
    blocked = set(opted_out)
    candidates = []
    if not isinstance(posts, list):
        raise ValueError("Expected a list of posts.")
    for post in posts:
        if not isinstance(post, dict):
            continue
        request = post.get("id")
        author = post.get("author_id")
        if not valid_id(request) or not valid_id(author) or author == bot_id:
            continue
        if request in seen:
            continue
        seen.add(request)
        parsed = command(post.get("text"), handle)
        if parsed is None:
            continue
        verb, language = parsed
        if verb != "stop" and (post.get("possibly_sensitive") is True or post.get("withheld")):
            continue
        candidates.append((post, author, verb, language))
        if verb == "stop":
            blocked.add(author)

    plans = []
    for post, author, verb, language in candidates:
        if verb == "stop":
            plans.append(Plan(post["id"], "opt_out", language))
        elif author not in blocked:
            target = reply_target(post)
            plans.append(Plan(post["id"], "lookup_required" if target else "no_target",
                              language, target))
    return plans


def preview_reply(plan, lookup=None):
    """Return a draft only. Never claim a video has been saved or downloaded."""
    if plan.action == "opt_out":
        return None
    zh = plan.language == "zh"
    if plan.action == "no_target":
        return ("请在视频原帖下回复保存指令。" if zh else
                "Please reply with your save request under the original video post.")
    if plan.action != "lookup_required" or not valid_id(plan.target_id):
        return None
    if lookup is None:
        return None  # A real target lookup is required before producing a link.
    if not isinstance(lookup, dict) or lookup.get("errors"):
        return None
    post = lookup.get("data")
    includes = lookup.get("includes", {})
    users = includes.get("users", []) if isinstance(includes, dict) else []
    if not isinstance(post, dict) or post.get("id") != plan.target_id:
        return None
    if post.get("possibly_sensitive") is not False or post.get("withheld"):
        return None
    scopes = post.get("scopes", {})
    if not isinstance(scopes, dict) or any(scopes.values()):
        return None
    author_id = post.get("author_id")
    if not valid_id(author_id) or not isinstance(users, list):
        return None
    authors = [u for u in users if isinstance(u, dict) and u.get("id") == author_id]
    if len(authors) != 1 or authors[0].get("protected") is not False or authors[0].get("withheld"):
        return None
    url = "https://x.com/i/status/" + plan.target_id
    return (f"原帖链接：{url}。请使用平台允许的保存方式。" if zh else
            f"Original post: {url}. Use the saving options permitted by the platform.")
