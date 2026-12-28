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
    return con

def plants():
    return pd.read_csv("plants.csv").fillna("")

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
    con.close()
    return added

def get_papers(plant_id=None):
    con = connect()
    df = pd.read_sql("SELECT * FROM papers ORDER BY year DESC, date_added DESC", con)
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
