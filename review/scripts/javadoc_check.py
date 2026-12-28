"""Checks Javadoc that a diff adds against the standard form. Reads `git diff -U0` on stdin, prints one finding per line.

Only blocks whose opening `/**` is an added line are checked, so existing Javadoc is left alone until it is touched.
"""
import re
import sys

FILE = re.compile(r"^\+\+\+ b/(.+)$")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")
THIRD_PERSON_VERB = re.compile(r"^[A-Z][a-z]+s\b")


def text_of(lines):
    parts = []
    for line in lines:
        line = line.strip()
        line = re.sub(r"^/\*\*", "", line)
        line = re.sub(r"\*/$", "", line)
        line = re.sub(r"^\*", "", line)
        parts.append(line.strip())
    return " ".join(p for p in parts if p).strip()


TYPE_DECLARATION = re.compile(
    r"^\s*(?:@\w+(?:\([^)]*\))?\s*)*(?:(?:public|protected|private|abstract|final|sealed|non-sealed|static)\s+)*"
    r"(?:class|interface|record|enum|@interface)\b")


def check(block, path, line_no, findings, documents_type):
    text = text_of(block)
    description = re.split(r"(?:^|\s)@\w+", text, maxsplit=1)[0].strip()
    where = f"{path}:{line_no}"
    if not description:
        return
    if "`" in text or "**" in text:
        findings.append(f"{where}: Markdown in Javadoc; use {{@code …}} or {{@link …}}: {description[:80]}")
    if not documents_type and not THIRD_PERSON_VERB.match(description):
        findings.append(f"{where}: the summary must be a third-person verb sentence ('Returns …'): {description[:80]}")
    if not description.endswith("."):
        findings.append(f"{where}: the summary must end with a period: {description[:80]}")
    sentences = re.findall(r"[.!?](?:\s+|$)", re.sub(r"\{@[^}]*\}", "x", description))
    if len(sentences) > 1:
        findings.append(f"{where}: Javadoc is one short sentence, not narration: {description[:80]}")


def main():
    findings, path, line_no, block, block_start = [], None, 0, None, 0
    finished = None  # a closed block waiting for the line after it, which says what it documents

    def flush(next_line):
        if finished is not None:
            block_lines, start, file = finished
            check(block_lines, file, start, findings, bool(TYPE_DECLARATION.match(next_line or "")))

    for raw in sys.stdin:
        raw = raw.rstrip("\n")
        m = FILE.match(raw)
        if m:
            flush(None)
            finished, path = None, m.group(1)
            continue
        m = HUNK.match(raw)
        if m:
            flush(None)
            finished, block, line_no = None, None, int(m.group(1))
            continue
        if not raw.startswith("+") or raw.startswith("+++"):
            flush(None)
            finished, block = None, None
            continue
        content = raw[1:]
        if finished is not None:
            flush(content)
            finished = None
        if block is None and content.strip().startswith("/**"):
            block, block_start = [], line_no
        if block is not None:
            block.append(content)
            if content.strip().endswith("*/"):
                finished, block = (block, block_start, path), None
        line_no += 1
    flush(None)
    print("\n".join(findings))


if __name__ == "__main__":
    main()
