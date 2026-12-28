HOW TO RUN (laptop with Python and internet)
1. Unzip the folder and open a terminal inside it.
2. pip install -r requirements.txt
3. streamlit run app.py
4. Choose a plant and click "Get latest papers".

FILES
app.py       frontend (screens)
backend.py   PubMed search, study type, APA style
database.py  saves papers in plants.db, copies to Google Sheets
plants.csv   the first 5 plants from the Zoology list

GOOGLE SHEETS (optional)
1. In Google Cloud, turn on the Google Sheets API and Google Drive API.
2. Create a service account, download its JSON key and save it here as credentials.json.
3. Make a sheet named PlantDiabetesDB and share it (Editor) with the service account's email.
4. In the app open "Google Sheets" and click the button.
Never share credentials.json with anyone.
