"""Backend: search PubMed and format references in APA style."""
import re
import xml.etree.ElementTree as ET
import requests

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
WORDS = ["diabetes", "diabetic", "antidiabetic", "anti-diabetic", "hypoglycemic",
         "antihyperglycemic", "alpha-glucosidase"]

def build_query(scientific_name, other_names=""):
    names = [scientific_name] + [n.strip() for n in other_names.split(";") if n.strip()]
    plant = " OR ".join(f'"{n}"[Title/Abstract]' for n in names)
    topic = " OR ".join(f'"{w}"[Title/Abstract]' for w in WORDS)
    return f"({plant}) AND ({topic})"

def study_type(text):
    """A guess from keywords. The zoology team should check it."""
    t = text.lower()
    rules = [("In silico", r"in[ -]silico|docking|network pharmacology"),
             ("Human", r"patients|clinical trial|participants"),
             ("Animal", r"\brats?\b|\bmice\b|rabbit|in vivo"),
             ("In vitro", r"in[ -]vitro|cell line")]
    return next((name for name, pattern in rules if re.search(pattern, t)), "Other")

def text_of(node, path):
    found = node.find(path)
    return "" if found is None else "".join(found.itertext()).strip()

def parse(xml):
    papers = []
    for art in ET.fromstring(xml).findall("PubmedArticle"):
        a = art.find("MedlineCitation/Article")
        authors = []
        for au in a.findall("AuthorList/Author"):
            last, first = text_of(au, "LastName"), text_of(au, "ForeName")
            if last:
                initials = " ".join(x[0] + "." for x in re.split(r"[ -]+", first) if x)
                authors.append(f"{last}, {initials}".rstrip(", "))
            else:
                authors.append(text_of(au, "CollectiveName"))
        date = a.find("Journal/JournalIssue/PubDate")
        year = re.search(r"\d{4}", " ".join(date.itertext()) if date is not None else "")
        title = text_of(a, "ArticleTitle")
        papers.append({
            "paper_id": text_of(art, "MedlineCitation/PMID"),
            "authors": "; ".join(authors),
            "year": int(year.group()) if year else 0,
            "title": title,
            "journal": text_of(a, "Journal/Title"),
            "volume": text_of(a, "Journal/JournalIssue/Volume"),
            "issue": text_of(a, "Journal/JournalIssue/Issue"),
            "pages": text_of(a, "Pagination/MedlinePgn"),
            "doi": text_of(art, "PubmedData/ArticleIdList/ArticleId[@IdType='doi']"),
            "study_type": study_type(title + " " + text_of(a, "Abstract")),
        })
    return papers

def search(scientific_name, other_names="", limit=300):
    r = requests.get(BASE + "esearch.fcgi", timeout=30, params={
        "db": "pubmed", "term": build_query(scientific_name, other_names),
        "retmax": limit, "sort": "pub_date", "retmode": "json"})
    r.raise_for_status()
    ids = r.json()["esearchresult"]["idlist"]
    if not ids:
        return []
    r = requests.get(BASE + "efetch.fcgi", timeout=30, params={
        "db": "pubmed", "id": ",".join(ids), "retmode": "xml"})
    r.raise_for_status()
    return parse(r.content)

def apa(p):
    names = [n for n in str(p["authors"]).split("; ") if n]
    if len(names) > 20:
        who = ", ".join(names[:19]) + ", . . . " + names[-1]
    elif len(names) > 1:
        who = ", ".join(names[:-1]) + ", & " + names[-1]
    else:
        who = names[0] if names else ""
    year = p["year"] or "n.d."
    title = str(p["title"]).rstrip(".")
    title += "" if title.endswith(("?", "!")) else "."
    source = f"*{p['journal']}*"
    if p["volume"]:
        source += f", *{p['volume']}*"
        if p["issue"]:
            source += f"({p['issue']})"
    if p["pages"]:
        source += f", {p['pages']}"
    link = f" https://doi.org/{p['doi']}" if p["doi"] else ""
    start = f"{who} ({year}). {title}" if who else f"{title} ({year})."
    return f"{start} {source}.{link}"
