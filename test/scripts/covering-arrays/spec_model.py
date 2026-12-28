"""Reads a requirements.md and the test-model.md beside it."""
import os
import re

from covering import Model

ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+"
REQ = re.compile(rf"^\s*(?:[-*] \*\*({ID})\*\*:?\s|\| *\**({ID})\** *\|)")
LEAD = re.compile(r"^[\s#>|*_+\-]*(?:\d+[.)]\s*)?(?:\[[ xX]\]\s*)?[\s*_`]*")
STRONG = re.compile(r"^\s*(?:#|>|\d+[.)]|[-*+]\s+\[[ xX]\]|\*\*|__|[-*+]\s+(?:\*\*|__))")
WIDTH = {"Models": 3, "Parameters": 4, "Constraints": 2, "Conditions": 5, "Own cases": 2}
LISTED = re.compile(rf"^({ID})(?![A-Za-z0-9-])")
CLAUSE = re.compile(r"^([\w-]+) (=|!=|in) \(?([^()]+)\)?$")
RESERVED = {"id", "expect", "proves", "checks", "gap"}
RISKS = {"money", "security", "data-loss"}
HIGH, NORMAL = 6, 4
MOST = 100_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cells(line):
    """A Markdown table row's cells; a `\\|` inside a cell is a literal pipe, as in GFM."""
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def table_rows(lines):
    rows = [cells(line) for line in lines if line.startswith("|")]
    return [r for r in rows if not set("".join(r)) <= set("-: ")][1:]


def sections(text, path):
    """Each `## ` section's table rows, checked for width; a `|` inside a cell would break the scenario table."""
    parts, name = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
        parts.setdefault(name, []).append(line)
    tables = {k: table_rows(v) for k, v in parts.items() if k}
    for name in ("Models", "Parameters", "Conditions"):
        require(name in tables, f"{path}: no '## {name}' table")
    for name, rows in tables.items():
        for row in rows:
            shown = "| " + " | ".join(row) + " |"
            require(name not in WIDTH or len(row) == WIDTH[name],
                    f"{path} ## {name}: {len(row)} cells, not {WIDTH.get(name)}, in {shown}")
            require(not any("|" in c for c in row), f"{path} ## {name}: a '|' inside a cell, in {shown}")
    return tables


def parse_cond(text, model, where):
    cond = []
    for part in text.strip().split(" and "):
        m = CLAUSE.match(part.strip())
        require(m, f"{where}: cannot read '{part}'")
        param, op, raw = m.groups()
        values = {v.strip() for v in raw.split(",")}
        require(param in model.domain, f"{where}: {model.name} has no parameter '{param}'")
        require(values <= set(model.domain[param]), f"{where}: unknown value in '{part}'")
        require(values != set(model.domain[param]), f"{where}: '{part}' lists every value; drop the clause")
        cond.append((param, op, values))
    return cond


def build_models(rows, strengths):
    factors, negatives, inputs = {}, {}, {}
    for model, param, role, raw in rows:
        values = [v.strip() for v in raw.split(",")]
        plain = [v[1:] if v.startswith("~") else v for v in values]
        require(param not in RESERVED, f"{model}: '{param}' is a reserved column name")
        require(model in strengths, f"{model}: not in the Models table")
        require(role in ("input", "data"), f"{model}.{param}: Role '{role}' is not input or data")
        require(all(plain) and not any(v.startswith("~") for v in plain) and len(set(plain)) == len(plain),
                f"{model}.{param}: an empty, repeated or doubly marked value")
        require(role == "input" or plain == values, f"{model}.{param}: an error value changes the answer, so the parameter is input")
        require(param not in dict(factors.get(model, [])), f"{model}: parameter '{param}' is listed twice")
        factors.setdefault(model, []).append((param, plain))
        negatives.setdefault(model, set()).update((param, v[1:]) for v in values if v.startswith("~"))
        inputs.setdefault(model, set())
        if role == "input":
            inputs[model].add(param)
    return {m: Model(m, factors[m], negatives[m], [], inputs[m], strengths[m]) for m in factors}


def load(requirements_path):
    text = open(requirements_path).read()
    lines = text.splitlines()
    requirements = list(dict.fromkeys(m.group(1) or m.group(2) for m in map(REQ.match, lines) if m))
    items = [m.group(1) for m in map(REQ.match, lines) if m and m.group(1)]
    twice = sorted({r for r in items if items.count(r) > 1})
    require(not twice, f"{requirements_path}: requirement {', '.join(twice)} is defined more than once")
    prefixes = {r.rsplit("-", 1)[0] for r in requirements}
    for n, line in enumerate(lines, 1):
        lead = LEAD.match(line).end()
        unread = not REQ.match(line) and LISTED.match(line[lead:])
        # Headings, quotes, numbered, checkbox and bold lines are requirement-shaped; any other line is one only when
        # its ID's prefix is a requirement prefix (so `- UTF-8 ...` and `| SHA-256 checksum | ... |` are prose).
        if unread and (STRONG.match(line) or unread.group(1).rsplit("-", 1)[0] in prefixes):
            raise ValueError(f"{requirements_path}:{n}: requirement {unread.group(1)}"
                             " is in a form the loader cannot read ('- **ID** text' or '| ID | text |')")
    require(requirements, f"{requirements_path}: no requirement found ('- **ID** text' or '| ID | text |')")
    model_path = os.path.join(os.path.dirname(os.path.abspath(requirements_path)), "test-model.md")
    body = open(model_path).read()
    title = body.splitlines()[0].lstrip("# ").strip()
    parts = sections(body, model_path)
    strengths = {}
    for name, risk, _ in parts["Models"]:
        require(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name), f"{name}: a model name is lowercase letters, digits and hyphens")
        require(name not in strengths, f"{name}: listed twice in Models")
        risks = {r.strip() for r in risk.split(",")}
        require(risks <= RISKS | {"none"} and risks, f"{name}: Risk '{risk}' is not none, money, security or data-loss")
        strengths[name] = HIGH if risks & RISKS else NORMAL
    models = build_models(parts["Parameters"], strengths)
    require(set(models) == set(strengths), f"Models with no Parameters: {', '.join(sorted(set(strengths) - set(models)))}")
    for name, model in models.items():
        size = 1
        for values in model.domain.values():
            size *= len(values)
        require(size <= MOST, f"{name}: {size:,} combinations before constraints; split the model below {MOST:,}")
    for name, rule in parts.get("Constraints", []):
        m = re.match(r"^if (.+) then (.+)$", rule)
        require(m and name in models, f"constraint '{rule}' on '{name}' is not 'if ... then ...' on a model")
        models[name].rules.append((parse_cond(m.group(1), models[name], rule), parse_cond(m.group(2), models[name], rule)))
    conditions = []
    for rid, name, kind, when, expect in parts["Conditions"]:
        require(name in models and kind in ("outcome", "check"), f"{rid}: bad model '{name}' or kind '{kind}'")
        require(rid in requirements, f"{rid}: not in {requirements_path}")
        require((kind == "outcome") == bool(expect), f"{rid}: an outcome needs Expect, a check has none")
        conditions.append({"id": rid, "model": name, "kind": kind, "text": when, "expect": expect,
                           "cond": parse_cond(when, models[name], rid)})
    own = parts.get("Own cases", [])
    require(all(rid in requirements for rid, _ in own), "Own cases name an unknown requirement")
    return title, requirements, models, conditions, own
