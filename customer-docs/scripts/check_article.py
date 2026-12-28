#!/usr/bin/env python3
"""Mechanical checks for a customer help article written in Markdown.

Checks (each finding is "line N: <check>: <message>"):
  one-h1          exactly one title: front matter "title:" (Mintlify .mdx) and no "# " heading, or one "# " heading
  em-dash         no em dash, no "--" and no spaced hyphen used as a dash
  sentence-length no sentence over 25 words
  average-length  average sentence length 20 words or fewer
  reading-grade   Flesch-Kincaid grade 8 or lower for the prose (a smoke alarm, not a target)
  banned-word     no "simple", "simply", "easy", "easily", "just", "obviously", "of course", "seamless",
                  "powerful", "intuitive", "please note"
  click           "select" rather than "click"
  link-text       no "click here", "here", "read more", "this link", "learn more" as link text
  internal        no code spans or blocks, HTTP status codes, API paths, snake_case or file names
  method          no words that tell how the product works inside ("algorithm", "machine learning", "LLM",
                  "confidence score", "threshold"): say what it does, not how
  steps           no numbered list, and no <Steps> block, longer than 7 steps
  alt-text        every image has alt text, under 155 characters, not starting "Image of"
  support         the article ends with the "Still stuck?" support line, or the <StillStuck /> snippet
  dead-link       no link to "#" or an empty address
  todo            no "TODO" left (a missing article to write or link)

Exit 0 with no findings, 1 with findings, 2 on bad usage.

Usage: python3 -I check_article.py article.md [more.md ...]
"""
import re
import sys

BANNED = ["simple", "simply", "easy", "easily", "just", "obviously", "of course", "seamless", "seamlessly",
          "powerful", "intuitive", "please note"]
BAD_LINK_TEXT = {"click here", "here", "read more", "this link", "learn more", "more"}
MAX_SENTENCE, MAX_AVERAGE, MAX_GRADE, MAX_STEPS, MAX_ALT = 25, 20, 8.0, 7, 155

LINK = re.compile(r"(!?)\[([^\]]*)\]\([^)]*\)")
HTTP_CODE = re.compile(r"\b(?:HTTP\s*)?[45]\d\d\b(?!\s*(?:pages|words|files|MB|GB|KB|days|people|lines|%))")
INTERNAL = [
    (re.compile(r"`[^`]+`"), "code span"),
    (re.compile(r"(?<![\w/])/v\d+/\S+"), "API path"),
    (re.compile(r"\b[a-z]+_[a-z_]+\b"), "snake_case name"),
    (re.compile(r"\b\w+\.(?:java|ts|tsx|js|py|sql|yaml|yml|json)\b"), "file name"),
    (re.compile(r"\b(?:endpoint|payload|null|boolean|enum|API)\b"), "engineering word"),
]
METHOD = re.compile(r"\b(?:algorithms?|machine learning|neural|LLMs?|GPT|language models?|embeddings?|"
                    r"heuristics?|confidence (?:score|level)s?|match scores?|thresholds?|OCR|vector)\b", re.I)


def words(text):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’.-]*", text)


def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:es|ed|e)$", "", w)
    count = len(re.findall(r"[aeiouy]+", w))
    return max(1, count)


def prose_lines(lines):
    """Yield (number, text, kind) for lines outside code blocks; kind is heading, table, list, image or text."""
    fenced = False
    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            fenced = not fenced
            yield number, line, "fence"
            continue
        if fenced:
            yield number, line, "code"
            continue
        if not stripped:
            yield number, line, "blank"
        elif re.match(r"^(import|export)\s", stripped):
            yield number, line, "mdx"
        elif stripped.startswith("#"):
            yield number, line, "heading"
        elif stripped.startswith("|"):
            yield number, line, "table"
        elif re.match(r"^(\d+\.|[-*+])\s", stripped):
            yield number, line, "list"
        else:
            yield number, line, "text"


def plain(text):
    text = LINK.sub(lambda m: m.group(2), text)
    text = re.sub(r"\*\*|__|[*>`#|]", " ", text)
    return re.sub(r"^\s*(\d+\.|[-*+])\s+", "", text)


def sentences(text):
    parts = re.split(r"(?<=[.!?])[\"”’)]*\s+(?=[A-Z\"“(])", text.strip())
    return [p for p in parts if words(p)]


def front_matter(lines):
    """The front matter's title and the number of lines it takes, or (None, 0)."""
    if not lines or lines[0].strip() != "---":
        return None, 0
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            title = next((l.split(":", 1)[1].strip().strip('"') for l in lines[1:end] if l.startswith("title:")), None)
            return title, end + 1
    return None, 0


def check(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    title, skip = front_matter(lines)
    lines = [""] * skip + lines[skip:]  # keep line numbers, drop the front matter from every check
    findings = []

    def add(number, name, message):
        findings.append(f"{path}:{number}: {name}: {message}")

    h1 = [n for n, line, kind in prose_lines(lines) if kind == "heading" and re.match(r"^#\s", line)]
    if title is not None and h1:
        add(h1[0], "one-h1", "the front matter title is the page title; remove the '# ' heading")
    elif title is None and len(h1) != 1:
        add(h1[1] if len(h1) > 1 else 1, "one-h1", f"{len(h1)} '# ' titles, want exactly 1")

    all_sentences, step_run, step_start = [], 0, 0
    for number, line, kind in prose_lines(lines):
        if kind == "code":
            add(number, "internal", "code block; customers never see code")
            continue
        if kind in ("fence", "mdx"):
            continue
        if "—" in line or " -- " in line or re.search(r"\s-\s", line) and kind != "table":
            add(number, "em-dash", "use a comma, colon, parentheses or a new sentence")
        if re.match(r"^\s*\d+\.\s", line):
            step_run, step_start = step_run + 1, step_start or number
        elif kind not in ("blank",) and not line.startswith(("   ", "\t")):
            if step_run > MAX_STEPS:
                add(step_start, "steps", f"{step_run} numbered steps, want {MAX_STEPS} or fewer")
            step_run, step_start = 0, 0
        for target in re.findall(r"\]\(([^)]*)\)", line):
            if target.strip() in ("", "#"):
                add(number, "dead-link", "link to a real article, or write [TODO: link to <title>]")
        if "TODO" in line:
            add(number, "todo", "a gap to fill before publishing")
        for image, text in LINK.findall(line):
            if image:
                if not text.strip():
                    add(number, "alt-text", "image has no alt text")
                elif len(text) > MAX_ALT:
                    add(number, "alt-text", f"alt text is {len(text)} characters, want under {MAX_ALT}")
                elif text.lower().startswith(("image of", "picture of", "screenshot of")):
                    add(number, "alt-text", "say what it shows, without 'Image of'")
            elif text.strip().lower() in BAD_LINK_TEXT:
                add(number, "link-text", f"'{text}' does not say where the link goes")
        body = plain(line)
        if kind in ("text", "list"):
            body = re.sub(r"</?[A-Z][A-Za-z]*[^>]*>", " ", body)  # Mintlify components: <Note>, <Step>, term tooltips
        lower = body.lower()
        for word in BANNED:
            if re.search(rf"\b{re.escape(word)}\b", lower):
                add(number, "banned-word", f"'{word}'")
        if re.search(r"\bclick(s|ed|ing)?\b", lower):
            add(number, "click", "say 'select'")
        for pattern, label in INTERNAL:
            hit = pattern.search(line if label == "code span" else body)
            if hit:
                add(number, "internal", f"{label} '{hit.group(0)}'")
        method = METHOD.search(body)
        if method:
            add(number, "method", f"'{method.group(0)}' tells how the product works; say what it does instead")
        if HTTP_CODE.search(body) and re.search(r"\b(error|status|code|http)\b", lower):
            add(number, "internal", "HTTP status code; quote the message the reader sees instead")
        if kind in ("text", "list"):
            for sentence in sentences(body):
                count = len(words(sentence))
                all_sentences.append(sentence)
                if count > MAX_SENTENCE:
                    add(number, "sentence-length", f"{count} words, want {MAX_SENTENCE} or fewer")
    if step_run > MAX_STEPS:
        add(step_start, "steps", f"{step_run} numbered steps, want {MAX_STEPS} or fewer")
    block, block_start = 0, 0
    for number, line in enumerate(lines, 1):
        if re.match(r"^\s*<Steps\b", line):
            block, block_start = 0, number
        elif re.match(r"^\s*<Step\b", line):
            block += 1
        elif re.match(r"^\s*</Steps>", line) and block > MAX_STEPS:
            add(block_start, "steps", f"{block} steps in <Steps>, want {MAX_STEPS} or fewer")

    if all_sentences:
        total_words = sum(len(words(s)) for s in all_sentences)
        average = total_words / len(all_sentences)
        if average > MAX_AVERAGE:
            add(1, "average-length", f"average sentence is {average:.1f} words, want {MAX_AVERAGE} or fewer")
        total_syllables = sum(syllables(w) for s in all_sentences for w in words(s))
        grade = 0.39 * average + 11.8 * total_syllables / max(total_words, 1) - 15.59
        if grade > MAX_GRADE:
            add(1, "reading-grade", f"Flesch-Kincaid grade {grade:.1f}, want {MAX_GRADE:g} or lower")

    tail = "\n".join(lines[-5:]).lower()
    if "still stuck" not in tail and "<stillstuck" not in tail:
        add(len(lines), "support", "end with 'Still stuck? Email support@example.com'")
    return findings


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) >= 2 else 2
    findings = [f for path in argv[1:] for f in check(path)]
    for finding in findings:
        print(finding)
    print(f"{len(findings)} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
