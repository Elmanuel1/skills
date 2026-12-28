"""What proves each requirement and user journey: a "### <ID>: <what it shows>" block with captioned screenshots, a video or the API calls."""
import base64
import json
import re
from html import escape, unescape
from http.client import HTTPException
from urllib.request import HTTPRedirectHandler, build_opener

from pr_body import FENCE, ID, cases, heading, requirement, section

IMAGE = re.compile(r"!\[([^\]]+)\]\((https://github\.com/user-attachments/assets/([\w-]+))\)")
# GitHub plays a video whose address stands alone on its line.
VIDEO = re.compile(r"^(https://github\.com/user-attachments/assets/([\w-]+))[ \t]*$", re.M)
CALL = re.compile(r"^(?:GET|POST|PUT|PATCH|DELETE) /.*^HTTP/\S+ \d{3}", re.M | re.S)
KINDS = {"screenshot": ("a screenshot with a caption", IMAGE), "api": ("the API request and its response", CALL), "video": ("a video", VIDEO)}
EXCUSE = re.compile(r"^No (?:screenshot|API call): \w", re.M)
# GitHub signs a private file's address for a few minutes, so the page carries the image or video itself.
SIGNED = re.compile(r'"(https://private-user-images\.githubusercontent\.com/\d+/\d+-([\w-]{36})\.[^"]+)"')
MOST_BYTES = 8_000_000


class NoRedirect(HTTPRedirectHandler):
    """Only GitHub's host for images and videos is fetched: a redirect to another one is an error."""

    def redirect_request(self, *_):
        return None


fetch = build_opener(NoRedirect).open
# Around a number while its JSON is laid out, so that 12.50 is not shown as 12.5.
NUMBER = "\ue000"
TOKENS = re.compile(r"""
    (?P<key>"(?:[^"\\\n]|\\.)*"(?=\s*:)) | (?P<string>"(?:[^"\\\n]|\\.)*") |
    (?P<verb>^(?:GET|POST|PUT|PATCH|DELETE)\b) | (?P<good>^HTTP/\S+\ [23].*$) | (?P<bad>^HTTP/\S+\ [45].*$) |
    (?P<key2>^[A-Za-z][\w-]*(?=:\ )) | (?P<word>\b(?:true|false|null)\b) | (?P<number>(?<![\w.-])-?\d+(?:\.\d+)?(?![\w.-]))
""", re.M | re.X)


def blocks(body):
    """The text under each "### <ID>, <ID>: <what it shows>" heading, by requirement ID."""
    found, names = {}, heading(body)
    for text in re.split(r"^### ", section(body, "Staging verification"), flags=re.M)[1:]:
        title = re.match(rf"{names}(?=:)", text)
        for name in title[0].split(", ") if title else []:
            found[name] = found.get(name, "") + "\n\n".join(part.strip() for part in text[title.end() + 1:].split("\n", 1)) + "\n\n"
    return found


def proof_of(case, found):
    """The blocks under the case's name, or under the ID of the requirement its row is about."""
    return found.get(case.name) or found.get(requirement(case.record), "")


def verdicts_only(text, names=ID):
    """A section without its code, and without a "not verified" that a proof quotes, such as "a buyer whose email is not verified"."""
    def line(found):
        # A line that opens with it speaks of the proof itself: "Not verified on stage yet."
        if re.match(rf"(?:### {names}:)?[\s*_>-]*(?:not|no API call|no screenshot)\b", found[0], re.I):
            return found[0]
        return re.sub(r"\bnot (?:yet )?(?:verified|deployed)\b", "", found[0], flags=re.I)

    def proof(found):
        return re.sub(r"^.+$", line, found[0], flags=re.M)
    return re.sub(rf"^### {names}:.*?(?=^#{{1,3}} |\Z)", proof, FENCE.sub("", text), flags=re.M | re.S)


def missing(body, kind):
    """What passed without its proof. A requirement shows this kind, or says why it can't; a journey always shows a video."""
    proof = blocks(body)

    def bare(name, kind, excused):
        wanted, pattern = KINDS[kind]
        names = [case.name for case in cases(body, name) if case.outcome == "passed"
                 and not pattern.search(proof_of(case, proof)) and not (excused and EXCUSE.search(proof_of(case, proof)))]
        return [f"{wanted} for {', '.join(names)}"] if names else []
    return bare("Requirements", kind, True) + bare("Journeys", "video", False)


def attachments(body_html):
    """Each screenshot and video in the description as a data address, by its ID on GitHub."""
    found, left = {}, MOST_BYTES
    # GitHub writes an address twice: once to show the file and once to link to it.
    for name, address in {name: address for address, name in SIGNED.findall(body_html)}.items():
        try:
            with fetch(unescape(address), timeout=20) as reply:
                content, kind = reply.read(left + 1), reply.headers.get_content_type()
        except (OSError, HTTPException, ValueError) as error:
            # The page links to a file it could not copy.
            print(f"Attachment {name} not copied: {error}")
            continue
        if len(content) <= left:
            left -= len(content)
            found[name] = f"data:{kind};base64,{base64.b64encode(content).decode()}"
    return found


def highlight(code):
    """The code with its JSON laid out and its parts marked for color."""
    head, gap, payload = code.strip().rpartition("\n\n")
    try:
        parsed = json.loads(payload, parse_float=lambda text: f"{NUMBER}{text}{NUMBER}", parse_int=lambda text: f"{NUMBER}{text}{NUMBER}")
        code = head + gap + re.sub(rf'"{NUMBER}(.*?){NUMBER}"', r"\1", json.dumps(parsed, indent=2, ensure_ascii=False))
    except (ValueError, RecursionError):
        code = code.strip()
    marked, end = "", 0
    for token in TOKENS.finditer(code):
        marked += f'{escape(code[end:token.start()])}<span class="{token.lastgroup.rstrip("2")}">{escape(token[0])}</span>'
        end = token.end()
    return marked + escape(code[end:])


def text_and_files(text, files):
    def picture(image):
        caption, address, name = image.groups()
        shown = f'<img src="{files[name]}" alt="">' if name in files else f'<a href="{address}">Open the screenshot</a>'
        return f"<figure>{shown}<figcaption>{caption}</figcaption></figure>"

    def video(found):
        address, name = found.groups()
        # The link stays under the player: it is all a viewer who asks for reduced motion sees.
        shown = f'<video src="{files[name]}" autoplay muted loop playsinline controls></video>' if name in files else ""
        return f'<figure>{shown}<figcaption><a href="{address}">Open the video</a></figcaption></figure>'
    shown = VIDEO.sub(video, IMAGE.sub(picture, escape(text)))
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", shown))


def show(text, files):
    """One block as HTML: words, captioned screenshots, videos and colored code."""
    parts = FENCE.split(text)
    shown = ""
    for place in range(0, len(parts), 3):
        shown += "".join(f"<div>{text_and_files(words, files)}</div>" for words in re.split(r"\n\s*\n", parts[place]) if words.strip())
        if place + 2 < len(parts):
            shown += f"<pre><code>{highlight(parts[place + 2])}</code></pre>"
    return shown
