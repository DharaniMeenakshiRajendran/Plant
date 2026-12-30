"""Database: SQLite file, with an optional copy to Google Sheets."""
import datetime as dt
import os
import sqlite3
import pandas as pd

DB = "plants.db"
FIELDS = ["paper_id", "plant_id", "authors", "year", "title", "journal",
          "volume", "issue", "pages", "doi", "study_type", "date_added"]

def connect():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS papers (%s, UNIQUE(paper_id, plant_id))"
                % ", ".join(FIELDS))
    con.execute("CREATE TABLE IF NOT EXISTS findings "
                "(paper_id, plant_id, compounds, actions, UNIQUE(paper_id, plant_id))")
    return con

def plants():
    return pd.read_csv("plants.csv").fillna("")

def add_plant(scientific_name, other_names, common_name, work_done):
    """Add a plant to plants.csv. Returns False if it is already there."""
    df = plants()
    if scientific_name.lower() in df.scientific_name.str.lower().str.strip().values:
        return False
    df.loc[len(df)] = {"plant_id": int(df.plant_id.max()) + 1, "scientific_name": scientific_name,
                       "other_names": other_names, "common_name": common_name, "work_done": work_done}
    df.to_csv("plants.csv", index=False)
    return True

def save_papers(plant_id, papers):
    """Save only new papers. Returns how many were added."""
    con = connect()
    before = con.total_changes
    with con:
        for p in papers:
            row = {**p, "plant_id": int(plant_id), "date_added": dt.date.today().isoformat()}
            con.execute("INSERT OR IGNORE INTO papers VALUES (%s)" % ",".join("?" * len(FIELDS)),
                        [row.get(f, "") for f in FIELDS])
    added = con.total_changes - before
    with con:
        for p in papers:
            if "compounds" not in p:
                continue
            key = (p["paper_id"], int(plant_id))
            old = con.execute("SELECT compounds, actions FROM findings "
                              "WHERE paper_id=? AND plant_id=?", key).fetchone() or ("", "")
            # keep what the other source already found
            merged = ["; ".join(dict.fromkeys(x for x in (a + "; " + p[f]).split("; ") if x))
                      for a, f in zip(old, ("compounds", "actions"))]
            con.execute("INSERT OR REPLACE INTO findings VALUES (?,?,?,?)", [*key, *merged])
            con.execute("UPDATE papers SET study_type=? WHERE paper_id=? AND plant_id=?",
                        [p["study_type"], *key])
    con.close()
    return added

def get_papers(plant_id=None):
    con = connect()
    df = pd.read_sql("SELECT papers.*, findings.compounds, findings.actions FROM papers "
                     "LEFT JOIN findings USING (paper_id, plant_id) "
                     "ORDER BY year DESC, date_added DESC", con).fillna("")
    con.close()
    return df if plant_id is None else df[df.plant_id == int(plant_id)]

def copy_to_google_sheets(sheet_name="PlantDiabetesDB"):
    if not os.path.exists("credentials.json"):
        raise FileNotFoundError("credentials.json is missing. See README.")
    import gspread
    book = gspread.service_account(filename="credentials.json").open(sheet_name)
    for name, df in (("Plants", plants()), ("Papers", get_papers())):
        try:
            tab = book.worksheet(name)
        except gspread.WorksheetNotFound:
            tab = book.add_worksheet(name, rows=1000, cols=20)
        tab.clear()
        tab.update([df.columns.tolist()] + df.astype(str).values.tolist())