"""Frontend: run with  streamlit run app.py"""
import streamlit as st
import backend
import database as db
import graph
import study

st.set_page_config(page_title="Plant–Diabetes Research Database", layout="wide")
st.title("Plant–Diabetes Research Database")
plants = db.plants()

page = st.sidebar.radio("Menu", ["Plant research", "Evidence map", "Add new", "Google Sheets"])
@st.cache_data(ttl=6 * 3600, show_spinner=False)
def weekly(plant_names):
    return backend.new_this_week(plant_names)

labels = {f"{r.scientific_name} ({r.common_name})": r for r in plants.itertuples()}

if page == "Plant research":
    p = labels[st.selectbox("Choose a plant (type to search)", list(labels))]
    st.subheader("Work done")
    st.write(p.work_done)

    all_tab, week_tab, graph_tab, study_tab = st.tabs(["All papers", "New this week", "Knowledge graph", "Study"])

    with week_tab:
        if st.button("Check this week"):
            st.session_state.check_week = True
        if st.session_state.get("check_week"):
            with st.spinner("Checking all plants..."):
                found, failed = weekly(tuple(
                    (int(r.plant_id), tuple(n.strip() for n in [r.scientific_name, *r.other_names.split(";")] if n.strip()))
                    for r in plants.itertuples()))
            if failed:
                st.error(f"Could not check {', '.join(failed)}, so this list may be incomplete.")
            mine = found.get(int(p.plant_id), [])
            db.save_papers(p.plant_id, mine)
            for x in mine:
                st.markdown(f"- {backend.apa(x)}")
            if not mine:
                st.info(f"No new paper for {p.common_name or p.scientific_name} this week.")
            others = [f"- {name} ({len(found[int(r.plant_id)])})" for name, r in labels.items()
                      if int(r.plant_id) in found and r.plant_id != p.plant_id]
            if others:
                st.markdown("**Other plants with new papers this week**\n\n" + "\n".join(others))

    with graph_tab:
        graph_area = st.container()  # filled after the papers are fetched

    with study_tab:
        study_area = st.container()

    with all_tab:
        if st.button("Get latest papers", type="primary"):
            for source, search in (("PubMed", backend.search), ("Europe PMC", backend.search_europepmc)):
                try:
                    found = search(p.scientific_name, p.other_names)
                    added = db.save_papers(p.plant_id, found)
                    st.success(f"{source}: found {len(found)} papers, {added} new.")
                except Exception as e:
                    st.error(f"Could not reach {source}. Check the internet and try again. ({e})")

        if st.button("Show clinical trials"):
            try:
                trials = backend.clinical_trials(p.scientific_name, p.other_names, p.common_name)
                if not trials:
                    st.info("No diabetes trials found for this plant on ClinicalTrials.gov.")
                for t in trials:
                    st.markdown(f"- [{t['title']}]({t['link']}) ({t['status']})")
            except Exception as e:
                st.error(f"Could not reach ClinicalTrials.gov. ({e})")

        df = db.get_papers(p.plant_id)
        with graph_area:
            compounds, pairs = graph.links(df)
            if compounds:
                st.graphviz_chart(graph.dot(p.common_name or p.scientific_name, compounds, pairs))
                st.caption("Numbers are how many saved papers mention them together. "
                           "A link does not prove that the compound causes the action.")
            else:
                st.info("No compounds found yet. Click Get latest papers in the All papers tab.")
        with study_area:
            name = p.common_name or p.scientific_name
            if df.empty:
                st.info("No papers saved yet. Click Get latest papers in the All papers tab.")
            else:
                st.subheader("Simple summary")
                st.markdown(study.summary(name, df))
                if study.action_counts(df):
                    st.subheader("How it may act")
                    st.graphviz_chart(study.diagram(name, df))
                st.caption("Made from words in saved papers. Many are animal or lab studies, "
                           "so this is not proof in humans and not medical advice.")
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

        for label, column in (("Compounds", "compounds"), ("Actions", "actions")):
            counts = df[column].str.split("; ").explode()
            counts = counts[counts.fillna("") != ""].value_counts().head(8)
            if not counts.empty:
                st.markdown(f"**{label} found:** " + ", ".join(f"{k} ({v})" for k, v in counts.items()))

        st.subheader("Latest 10 papers (APA style)")
        if df.empty:
            st.info("No saved papers match. Click Get latest papers or clear the filters.")
        for n, row in enumerate(df.head(10).to_dict("records"), 1):
            st.markdown(f"{n}. {backend.apa(row)}")
            st.caption(f"{row['study_type']}, saved on {row['date_added']}")
            if row["compounds"] or row["actions"]:
                st.caption(f"Compounds: {row['compounds'] or '-'} | Actions: {row['actions'] or '-'}")
        if not df.empty:
            st.download_button("Download these results", df.to_csv(index=False), "papers.csv")

elif page == "Evidence map":
    kinds = ["Human", "Animal", "In vitro", "In silico", "Review", "Other"]
    papers = db.get_papers()
    names = {int(r.plant_id): name for name, r in labels.items()}
    table = (papers.groupby(["plant_id", "study_type"]).size().unstack(fill_value=0)
             .reindex(index=list(names), columns=kinds, fill_value=0))
    table.index = [names[i] for i in table.index]
    word = st.text_input("Search plant")
    if word:
        table = table[table.index.str.contains(word, case=False, regex=False)]

    st.subheader("Evidence map (number of saved papers)")
    st.dataframe(table)

    st.subheader("Possible research gaps")
    for name, row in table.iterrows():
        if row.sum() == 0:
            st.markdown(f"- **{name}**: not searched yet, or no papers saved.")
            continue
        missing = [k for k in ["Human", "Animal", "In vitro"] if row[k] == 0]
        few = [f"{k} ({row[k]})" for k in ["Human", "Animal", "In vitro"] if 0 < row[k] < 3]
        parts = ([f"no {', '.join(missing)} studies"] if missing else []) + \
                ([f"very few: {', '.join(few)}"] if few else [])
        st.markdown(f"- **{name}**: {'; '.join(parts) or 'no clear gap by study type'}.")
    st.caption("Based only on saved papers, and study type is a guess from words. "
               "Check PubMed before calling something a gap.")

elif page == "Add new":
    paper_tab, plant_tab = st.tabs(["Paper", "Plant"])
    with paper_tab:
        with st.form("add", clear_on_submit=True):
            p = labels[st.selectbox("Plant", list(labels))]
            title = st.text_input("Title")
            authors = st.text_input("Authors, like: Kumar, A.; Devi, S.")
            year = st.number_input("Year", 1900, 2100, 2026)
            journal = st.text_input("Journal")
            volume, issue = st.text_input("Volume"), st.text_input("Issue")
            pages, doi = st.text_input("Pages"), st.text_input("DOI (without https://doi.org/)")
            kind = st.selectbox("Study type", ["In silico", "In vitro", "Animal", "Human", "Review", "Other"])
            if st.form_submit_button("Save paper"):
                if not title.strip():
                    st.error("Enter the title.")
                else:
                    added = db.save_papers(p.plant_id, [dict(
                        paper_id=doi.strip().lower() or title.strip().lower(), title=title,
                        authors=authors, year=int(year), journal=journal, volume=volume,
                        issue=issue, pages=pages, doi=doi.strip(), study_type=kind)])
                    st.success("Saved." if added else "This paper is already saved.")
    with plant_tab:
        with st.form("plant", clear_on_submit=True):
            name = st.text_input("Scientific name (required)").strip()
            common = st.text_input("Common name").strip()
            other = st.text_input("Other scientific names, separated by ;").strip()
            work = st.text_area("Work done (can be filled later)").strip()
            if st.form_submit_button("Save plant"):
                if not name:
                    st.error("Enter the scientific name.")
                elif db.add_plant(name, other, common, work):
                    st.success("Saved. Choose it in Plant research.")
                else:
                    st.warning("This plant is already in the list.")

else:
    st.write("Copies the Plants and Papers tables to the sheet named PlantDiabetesDB.")
    if st.button("Copy to Google Sheets"):
        try:
            db.copy_to_google_sheets()
            st.success("Copied to Google Sheets.")
        except Exception as e:
            st.error(f"Not copied: {e!r}")