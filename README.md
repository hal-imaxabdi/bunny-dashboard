# Bunny video analytics dashboard

A Streamlit dashboard that reads the read-only API of the Moodle plugin `local_bunnyanalytics`
and shows video analytics for lecturers. It never writes anything to Moodle.

## Setup (Windows)
1. Install Python 3.10+ and open a terminal in this folder.
2. `python -m venv .venv` then `.venv\Scripts\activate`
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and fill in `API_TOKEN` (Moodle: Site administration > Plugins > Local plugins >
   Bunny Stream video analytics > Portal API). Keep Laragon running.
5. `streamlit run app.py`

## How it works
- `src/api_client.py` calls the API (courses, videos, sessions, summary) with the token in a header.
- `src/sync.py` copies the data into `data/bunny.db`. Sessions use `sinceid`, so a refresh only downloads new ones.
- `src/data.py` loads it into pandas, converts times to Asia/Jakarta and anonymises student IDs.
- `src/charts.py` has the Plotly charts, `app.py` is the page.

## Good to know
- A session appears in the API only after it has finished (pause, idle, page closed or video ended).
- Completion and average coverage are all-time per video (from the plugin's summary). The date filter applies to session charts.
- "Not started" is a count: the API gives the number of enrolled students, not their names.
- Drop-off by minute needs a small plugin addition (return the watched ranges per session).

## Test without Moodle
`python tools/mock_moodle.py`, then in `.env` set `MOODLE_URL=http://localhost:8099` and `API_TOKEN=test`.
Delete `data/bunny.db` when you switch back to the real Moodle.
