"""Greedy t-way covering arrays with constraints and error values.

Error values follow PICT's rule: a row holds at most one, and a row that holds one covers only the
tuples that contain it, so an error never hides the valid values around it.
"""
import itertools
import random


def clause_holds(clause, assign):
    param, op, values = clause
    if param not in assign:
        return None
    return (assign[param] in values) != (op == "!=")


def cond_holds(cond, assign):
    results = [clause_holds(c, assign) for c in cond]
    if False in results:
        return False
    if None in results:
        return None
    return True


class Model:
    def __init__(self, name, factors, negatives, rules, inputs, strength):
        self.name = name
        self.strength = strength
        self.names = [f for f, _ in factors]
        self.domain = dict(factors)
        self.negatives = negatives
        self.rules = rules
        self.inputs = inputs
        self._memo = {}

    def errors(self, assign):
        return [(f, v) for f, v in assign.items() if (f, v) in self.negatives]

    def valid(self, assign):
        if len(self.errors(assign)) > 1:
            return False
        return not any(cond_holds(a, assign) is True and cond_holds(b, assign) is False for a, b in self.rules)

    def extendable(self, assign, clean):
        """Whether some valid full row holds `assign`; with clean, a row that holds no error value."""
        key = (frozenset(assign.items()), clean)
        if key in self._memo:
            return self._memo[key]
        free = [f for f in self.names if f not in assign]
        ok = self.valid(assign) and not (clean and self.errors(assign))
        ok = ok and (not free or any(self.extendable({**assign, free[0]: v}, clean) for v in self.domain[free[0]]))
        self._memo[key] = ok
        return ok


def covered(model, assign, combos):
    errors = model.errors(assign)
    tuples = (tuple((f, assign[f]) for f in c) for c in combos if all(f in assign for f in c))
    return {t for t in tuples if all(e in t for e in errors)}


def required(model, combos):
    candidates = (dict(zip(combo, vals)) for combo in combos
                  for vals in itertools.product(*(model.domain[f] for f in combo)))
    return {tuple(a.items()) for a in candidates
            if len(model.errors(a)) <= 1 and model.extendable(a, not model.errors(a))}


def build_row(model, seed, by_factor, uncovered, rng):
    assign = dict(seed)
    clean = not model.errors(assign)
    rest = [f for f in model.names if f not in assign]
    rng.shuffle(rest)
    total = 0
    for f in rest:
        ready = [c for c in by_factor[f] if all(g == f or g in assign for g in c)]
        options = [(len(covered(model, {**assign, f: v}, ready) & uncovered), rng.random(), v)
                   for v in model.domain[f] if model.extendable({**assign, f: v}, clean)]
        gain, _, value = max(options)
        assign[f] = value
        total += gain
    return total, {f: assign[f] for f in model.names}


def valid_rows(model):
    """Every valid row, one at a time, so a large model never sits in memory."""
    for vals in itertools.product(*(model.domain[f] for f in model.names)):
        row = dict(zip(model.names, vals))
        if model.valid(row):
            yield row


def generate(model, t, candidates=8, seed=7, prior=()):
    """Rows that cover every required t-tuple. Prior rows (an earlier set) are kept first, in order, when they are
    still valid and still cover something, so a model change keeps most scenarios (PICT's seeding)."""
    t = min(t, len(model.names))
    combos = list(itertools.combinations(model.names, t))
    by_factor = {f: [c for c in combos if f in c] for f in model.names}
    uncovered = required(model, combos)
    rng = random.Random(seed)
    rows = []
    for row in prior:
        fits = set(row) == set(model.names) and all(row[f] in model.domain[f] for f in model.names)
        gain = fits and model.valid(row) and covered(model, row, combos) & uncovered
        if gain:
            rows.append({f: row[f] for f in model.names})
            uncovered -= gain
    seeds = sorted(uncovered)
    while uncovered:
        built = []
        for _ in range(candidates):
            i = rng.randrange(len(seeds))
            while seeds[i] not in uncovered:
                seeds[i] = seeds[-1]
                seeds.pop()
                i = rng.randrange(len(seeds))
            built.append(build_row(model, seeds[i], by_factor, uncovered, rng))
        row = max(built, key=lambda pair: pair[0])[1]
        rows.append(row)
        uncovered -= covered(model, row, combos)
    return rows
