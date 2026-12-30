"""Study view: a simple summary and a mechanism diagram from the saved papers."""
from collections import Counter

# action: (simple meaning, what it does in the body, result)
MEANING = {
    "Lowers blood sugar": ("sugar level in blood goes down", "Less sugar in blood", "Better sugar control"),
    "Increases insulin release": ("pancreas releases more insulin", "Cells take in more sugar", "Better sugar control"),
    "Improves insulin sensitivity": ("body responds better to insulin", "Cells take in more sugar", "Better sugar control"),
    "Blocks sugar-digesting enzymes": ("food breaks into sugar more slowly", "Smaller sugar rise after meals", "Better sugar control"),
    "Protects beta cells": ("protects the cells that make insulin", "Insulin making is preserved", "Better sugar control"),
    "Antioxidant": ("reduces cell damage from oxidative stress", "Less cell damage", "May reduce complications"),
    "Lowers lipids": ("lowers fats such as cholesterol", "Less fat in blood", "May reduce complications"),
}

def action_counts(df):
    return Counter(a for value in df.actions for a in str(value).split("; ") if a in MEANING)

def summary(plant, df):
    kinds = df.study_type.value_counts()
    lines = [f"{len(df)} papers are saved for {plant}: " +
             ", ".join(f"{n} {k.lower()}" for k, n in kinds.items()) + "."]
    for action, n in action_counts(df).most_common(4):
        lines.append(f"- {action} ({n} papers): {MEANING[action][0]}.")
    return "\n".join([lines[0], ""] + lines[1:])

def diagram(plant, df, top=4):
    q = lambda text: '"' + str(text).replace('"', "'") + '"'
    edges = []
    for action, _ in action_counts(df).most_common(top):
        _, effect, result = MEANING[action]
        for edge in ((plant, action), (action, effect), (effect, result)):
            line = f"{q(edge[0])} -> {q(edge[1])};"
            if line not in edges:
                edges.append(line)
    return "\n".join(["digraph {", "rankdir=LR;", "node [shape=box];", *edges, "}"])
