"""Knowledge graph: plant -> compound -> action, built from the saved papers."""
from collections import Counter

def links(df, top=6):
    """Top compounds, and the actions named in the same papers."""
    split = lambda value: [x for x in str(value).split("; ") if x]
    compounds, pairs = Counter(), Counter()
    for row in df.to_dict("records"):
        for c in split(row["compounds"]):
            compounds[c] += 1
            pairs.update((c, a) for a in split(row["actions"]))
    best = dict(compounds.most_common(top))
    strongest = [(c, a, n) for c in best for (x, a), n in pairs.most_common() if x == c]
    return best, strongest

def dot(plant, compounds, pairs, per_compound=3):
    q = lambda text: '"' + str(text).replace('"', "'") + '"'
    lines = ["digraph {", "rankdir=LR;", "node [shape=box, style=\"rounded,filled\", fillcolor=white];",
             f"{q(plant)} [fillcolor=palegreen];"]
    for c, n in compounds.items():
        lines.append(f"{q(plant)} -> {q(c)} [label={q(n)}];")
        for _, action, count in [p for p in pairs if p[0] == c][:per_compound]:
            lines.append(f"{q(action)} [fillcolor=lightblue];")
            lines.append(f"{q(c)} -> {q(action)} [label={q(count)}];")
    return "\n".join(lines + ["}"])
