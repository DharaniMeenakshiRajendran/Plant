"""Frontend: run with  streamlit run app.py"""
import streamlit as st
import backend
import database as db

st.set_page_config(page_title="Plant–Diabetes Research Database", layout="wide")
st.title("Plant–Diabetes Research Database")
plants = db.plants()

page = st.sidebar.radio("Menu", ["Plant research", "Overview", "Add a paper", "Google Sheets"])
labels = {f"{r.scientific_name} ({r.common_name})": r for r in plants.itertuples()}

if page == "Plant research":
    p = labels[st.selectbox("Choose a plant", list(labels))]
    st.subheader("Work done")
    st.write(p.work_done)

    if st.button("Get latest papers", type="primary"):
        try:
            found = backend.search(p.scientific_name, p.other_names)
            st.success(f"Found {len(found)} papers, {db.save_papers(p.plant_id, found)} new.")
        except Exception as e:
            st.error(f"Could not reach PubMed. Check the internet and try again. ({e})")

    df = db.get_papers(p.plant_id)
    a, b, c, d = st.columns(4)
    author = a.text_input("Author")
    year = b.selectbox("Year", ["All"] + sorted(df.year.unique().tolist(), reverse=True))
    kind = c.selectbox("Study type", ["All"] + sorted(df.study_type.unique().tolist()))
    word = d.text_input("Word in title")
    if author:
        df = df[df.authors.str.contains(author, case=False, regex=False)]
    if year != "All":
        df = df[df.year == year]
    if kind != "All":
        df = df[df.study_type == kind]
    if word:
        df = df[df.title.str.contains(word, case=False, regex=False)]

    st.subheader("Latest 10 papers (APA style)")
    if df.empty:
        st.info("No saved papers match. Click Get latest papers or clear the filters.")
    for n, row in enumerate(df.head(10).to_dict("records"), 1):
        st.markdown(f"{n}. {backend.apa(row)}")
        st.caption(f"{row['study_type']}, saved on {row['date_added']}")
    if not df.empty:
        st.download_button("Download these results", df.to_csv(index=False), "papers.csv")

elif page == "Overview":
    counts = db.get_papers().groupby("plant_id").size()
    table = plants[["plant_id", "scientific_name", "common_name"]].copy()
    table["saved_papers"] = table.plant_id.map(counts).fillna(0).astype(int)
    st.dataframe(table, hide_index=True)
    st.bar_chart(table.set_index("scientific_name")["saved_papers"])
    st.caption("A low count can mean a research gap, but only after you have searched that plant.")

elif page == "Add a paper":
    with st.form("add", clear_on_submit=True):
        p = labels[st.selectbox("Plant", list(labels))]
        title = st.text_input("Title")
        authors = st.text_input("Authors, like: Kumar, A.; Devi, S.")
        year = st.number_input("Year", 1900, 2100, 2026)
        journal = st.text_input("Journal")
        volume, issue = st.text_input("Volume"), st.text_input("Issue")
        pages, doi = st.text_input("Pages"), st.text_input("DOI (without https://doi.org/)")
        kind = st.selectbox("Study type", ["In silico", "In vitro", "Animal", "Human", "Other"])
        if st.form_submit_button("Save paper"):
            if not title.strip():
                st.error("Enter the title.")
            else:
                added = db.save_papers(p.plant_id, [dict(
                    paper_id=doi.strip().lower() or title.strip().lower(), title=title,
                    authors=authors, year=int(year), journal=journal, volume=volume,
                    issue=issue, pages=pages, doi=doi.strip(), study_type=kind)])
                st.success("Saved." if added else "This paper is already saved.")

else:
    st.write("Copies the Plants and Papers tables to the sheet named PlantDiabetesDB.")
    if st.button("Copy to Google Sheets"):
        try:
            db.copy_to_google_sheets()
            st.success("Copied to Google Sheets.")
        except Exception as e:
            st.error(f"Not copied: {e!r}")
