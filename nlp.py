"""Basic NLP: find compounds, actions and study type by matching words."""
import re

COMPOUNDS = ["quercetin", "kaempferol", "rutin", "isoquercitrin", "catechin", "allicin",
             "S-allyl cysteine", "S-methyl cysteine", "diallyl disulfide", "ajoene", "thiosulfinate",
             "aegelin", "marmelosin", "umbelliferone", "lupeol", "limonene", "gallic acid",
             "ellagic acid", "ferulic acid", "chlorogenic acid", "polysaccharide",
             "oligosaccharide", "pectin", "flavonoid", "saponin", "tannin", "alkaloid"]

ACTIONS = {
    "Lowers blood sugar": r"hypoglyca?emic|antihyperglyca?emic|(reduc|lower|decreas)\w* (\w+ )?(blood |plasma |serum )?(glucose|sugar)",
    "Increases insulin release": r"insulin (secretion|release)|secretagogue",
    "Improves insulin sensitivity": r"insulin (sensitivity|resistance)",
    "Blocks sugar-digesting enzymes": r"(alpha|α)[- ](glucosidase|amylase)",
    "Protects beta cells": r"(beta|β)[- ]cell|islet",
    "Antioxidant": r"antioxidant|oxidative stress",
    "Lowers lipids": r"hypolipid|antihyperlipid|cholesterol|triglyceride",
}

def compounds(text):
    return "; ".join(c for c in COMPOUNDS
                     if re.search(r"\b" + re.escape(c) + r"s?\b", text, re.I))

def actions(text):
    return "; ".join(a for a, pattern in ACTIONS.items() if re.search(pattern, text, re.I))

def study_type(title, abstract=""):
    """A guess from words. The zoology team should check it."""
    title, text = title.lower(), (title + " " + abstract).lower()
    if re.search(r"\breview\b|meta-analysis", title) or re.search(r"systematic review|meta-analysis|this review", text):
        return "Review"
    rules = [("In silico", r"in[ -]silico|docking|network pharmacology"),
             ("Human", r"patients|clinical trial|participants"),
             ("Animal", r"\brats?\b|\bmice\b|rabbit|in vivo"),
             ("In vitro", r"in[ -]vitro|cell line")]
    return next((name for name, pattern in rules if re.search(pattern, text)), "Other")
