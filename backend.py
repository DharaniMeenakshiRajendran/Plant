"""Backend: search PubMed and format references in APA style."""
import datetime as dt
import re
import time
import xml.etree.ElementTree as ET
import requests
import nlp

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
WORDS = ["diabetes", "diabetic", "antidiabetic", "anti-diabetic", "hypoglycemic",
         "antihyperglycemic", "alpha-glucosidase"]

def build_query(scientific_name, other_names=""):
    names = [scientific_name] + [n.strip() for n in other_names.split(";") if n.strip()]
    plant = " OR ".join(f'"{n}"[Title/Abstract]' for n in names)
    topic = " OR ".join(f'"{w}"[Title/Abstract]' for w in WORDS)
    return f"({plant}) AND ({topic})"

def extract(title, abstract):
    text = title + " " + abstract
    return {"abstract": abstract, "study_type": nlp.study_type(title, abstract),
            "compounds": nlp.compounds(text), "actions": nlp.actions(text)}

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
            **extract(title, " ".join("".join(t.itertext()) for t in a.findall("Abstract/AbstractText"))),
        })
    return papers

def search(scientific_name, other_names="", limit=300, days=None):
    params = {"db": "pubmed", "term": build_query(scientific_name, other_names),
              "retmax": limit, "sort": "pub_date", "retmode": "json"}
    if days:  # only papers added to PubMed in the last few days
        params.update(reldate=days, datetype="edat")
    r = requests.get(BASE + "esearch.fcgi", timeout=30, params=params)
    r.raise_for_status()
    ids = r.json()["esearchresult"]["idlist"]
    if not ids:
        return []
    r = requests.get(BASE + "efetch.fcgi", timeout=30, params={
        "db": "pubmed", "id": ",".join(ids), "retmode": "xml"})
    r.raise_for_status()
    return parse(r.content)

def search_europepmc(scientific_name, other_names="", limit=300, days=None):
    """Papers from Europe PMC, in the same format as PubMed papers."""
    names = [scientific_name] + [n.strip() for n in other_names.split(";") if n.strip()]
    either = lambda words: " OR ".join(f'TITLE:"{w}" OR ABSTRACT:"{w}"' for w in words)
    query = f"({either(names)}) AND ({either(WORDS)})"
    if days:
        today = dt.date.today()
        query += f" AND FIRST_PDATE:[{today - dt.timedelta(days=days)} TO {today}]"
    r = requests.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", timeout=60,
                     params={"query": query, "format": "json",
                             "resultType": "core", "pageSize": limit, "sort": "P_PDATE_D desc"})
    r.raise_for_status()
    papers = []
    for x in r.json()["resultList"]["result"]:
        authors = []
        for name in x.get("authorString", "").rstrip(".").split(", "):
            last, _, initials = name.rpartition(" ")
            if last and initials.isupper():
                name = last + ", " + " ".join(c + "." for c in initials if c.isalpha())
            authors.append(name)
        info = x.get("journalInfo", {})
        year = str(x.get("pubYear", ""))
        title = re.sub(r"<[^>]+>", "", x.get("title", ""))
        papers.append({
            "paper_id": x.get("pmid") or x.get("id", ""),
            "authors": "; ".join(authors),
            "year": int(year) if year.isdigit() else 0,
            "title": title,
            "journal": info.get("journal", {}).get("title", ""),
            "volume": info.get("volume", ""),
            "issue": info.get("issue", ""),
            "pages": x.get("pageInfo", ""),
            "doi": x.get("doi", ""),
            **extract(title, x.get("abstractText", "")),
        })
    return papers

def clinical_trials(scientific_name, other_names="", common_name=""):
    """Diabetes trials on this plant from ClinicalTrials.gov."""
    text = ";".join([scientific_name, other_names, common_name])
    names = [n.strip() for n in re.split(r"[;()]", text) if n.strip()]
    r = requests.get("https://clinicaltrials.gov/api/v2/studies", timeout=30, params={
        "query.cond": "diabetes", "pageSize": 50,
        "query.intr": " OR ".join(f'"{n}"' for n in names)})
    r.raise_for_status()
    trials = []
    for s in r.json().get("studies", []):
        info = s["protocolSection"]["identificationModule"]
        status = s["protocolSection"].get("statusModule", {})
        trials.append({"id": info["nctId"], "title": info.get("briefTitle", ""),
                       "status": status.get("overallStatus", ""),
                       "link": "https://clinicaltrials.gov/study/" + info["nctId"]})
    return trials

def new_this_week(plants, days=7, group=20):
    """plants: (plant_id, [names]). Searches many plants in a few requests.
    Returns {plant_id: [papers]} and the sources that could not be reached."""
    found, failed = {}, set()
    for start in range(0, len(plants), group):
        part = plants[start:start + group]
        names = [n for _, plant_names in part for n in plant_names]
        for source, find in (("PubMed", search), ("Europe PMC", search_europepmc)):
            try:
                papers = find(names[0], ";".join(names[1:]), days=days)
            except Exception:
                failed.add(source)
                continue
            for x in papers:
                text = (x["title"] + " " + x["abstract"]).lower()
                for plant_id, plant_names in part:
                    if any(n.lower() in text for n in plant_names):
                        found.setdefault(plant_id, {}).setdefault(x["paper_id"], x)
            time.sleep(0.4)  # be gentle with the free websites
    return {k: list(v.values()) for k, v in found.items()}, sorted(failed)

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
    source = f"*{p['journal']}*" if p["journal"] else "Preprint"
    if p["volume"]:
        source += f", *{p['volume']}*"
        if p["issue"]:
            source += f"({p['issue']})"
    if p["pages"]:
        source += f", {p['pages']}"
    link = f" https://doi.org/{p['doi']}" if p["doi"] else ""
    start = f"{who} ({year}). {title}" if who else f"{title} ({year})."
    return f"{start} {source}.{link}"