# BOQ AI Harness

An AI harness for **BOQ (Bill of Quantities)** work. A router model picks one of two LLMs for each question, and the chosen model answers by calling **3 Python tools** (run on the server) and **3 Flutter tools** (run inside the app). Users can also **upload a BOQ Excel file** and ask questions about it.

**Live demo**
- App: https://boq-harness-app.vercel.app
- API docs: https://boq-harness.vercel.app/docs

---

## Architecture

```mermaid
flowchart TD
    U[User in Flutter app] -->|question + uploaded BOQ rows| S[FastAPI server /ask]
    S --> R{Router model<br/>gpt-oss-20b}
    R -->|SIMPLE| F[Fast model<br/>gpt-oss-20b]
    R -->|COMPLEX| M[Smart model<br/>gpt-oss-120b]
    F --> L[Tool-calling loop]
    M --> L
    L -->|Python tool| P[quantity_estimator<br/>cost_calculator<br/>boq_file_query]
    P --> L
    L -->|Flutter tool: pause| A[App runs tool on device<br/>unit_converter<br/>area_calculator<br/>boq_sheet]
    A -->|/continue with result| L
    L -->|no more tool calls| ANS[Final answer]
```

1. The app sends the question to `/ask`.
2. The **router** (a quick call to the small model) labels it **SIMPLE** or **COMPLEX** and picks the fast or smart model.
3. The chosen model plans **tool calls**. It never does arithmetic itself; the tools do.
4. **Python tools** run on the server immediately.
5. **Flutter tools** run in the app: the server **pauses** and returns `need_flutter_tools` with the conversation so far. The app runs the tools and calls `/continue` with the results.
6. The loop ends when the model replies without tool calls.

**Stateless server:** the server stores nothing between requests. The app carries the conversation and the uploaded file's rows, which is why the backend runs on serverless Vercel functions.

---

## Tools

| Tool | Runs in | What it does |
|---|---|---|
| `quantity_estimator` | Python (server) | Concrete volume + mix ratio → cement bags, sand, aggregate |
| `cost_calculator` | Python (server) | Material quantities → cost using built-in rates |
| `boq_file_query` | Python (server) | Questions about an uploaded BOQ: `summary`, `search`, `unit_rate_items`, `top_items`, `check` |
| `unit_converter` | Flutter (app) | ft↔m, sqft↔sqm, cft↔cum, kg↔tonne |
| `area_calculator` | Flutter (app) | Floor area, wall area, volume from dimensions |
| `boq_sheet` | Flutter (app) | The user's own BOQ in the app: add / show / clear |

---

## BOQ file upload

Click **Upload BOQ** in the app and choose an `.xlsx` file. The server (`/upload-boq`) reads it and immediately shows:
- item count and unit-rate-only ("UR") items
- supply and installation totals per part, and the grand total
- checks: Qty × Rate mismatches and unit warnings (e.g. pipe fittings measured in metres instead of numbers)

Then ask questions such as *"Total cost of all 200 NB items?"*, *"Which items are UR?"*, *"5 most expensive items?"*.

### Supported files

| | |
|---|---|
| Format | `.xlsx` (not `.xls`, PDF or CSV yet) |
| Size | up to 4.5 MB per upload (Vercel function request limit) |
| Required | a header row with a description column (*Description*, *Particulars*, *Item*) and a quantity column (*Qty*, *Quantity*) |
| Detected automatically | S.No, Unit/UOM, Rate, Amount, Supply / Installation (also *Erection*, *Labour*), in any column order |
| Storage | none: files are read, summarised and returned to the app, never saved |

### How the reader handles different layouts

- Finds the header row by its column names, in the first 40 rows of each sheet.
- Combines each column's header with up to two sub-header rows, so a merged "Rate (INR)" above "Supply" / "Installation" becomes the supply-rate and installation-rate columns.
- Reads **every sheet**; if a sheet has no "Part" rows, the sheet name becomes the part.
- Skips *Total*, *Sub Total*, *Grand Total* and *Carried forward* rows, so nothing is counted twice.
- Joins heading rows with the size rows under them (e.g. "M.S. pipe ... | Size 200 NB").
- Treats `UR` quantities as rate-only items (kept out of totals).
- Calculates amounts from Qty × Rate when there is no Amount column.

**Tested on a real fire-protection BOQ** (133 items, 2 parts, supply + installation): totals matched the source sheet exactly, 0 Qty × Rate errors were found, and the checks flagged unit and formatting inconsistencies (bends measured in metres, mixed "Nos"/"Nos." units, inconsistent serial numbering, and a "total with tax" row that adds no tax). Also tested on single-rate BOQs, multi-sheet BOQs, BOQs without an Amount column, and one-row supply/installation headers.

---

## API

| Endpoint | Purpose |
|---|---|
| `GET /` | Health check |
| `POST /upload-boq` | Upload an `.xlsx` BOQ (multipart); returns items, summary and checks |
| `POST /ask` | `{"question", "boq_items"?}` → final answer, or `need_flutter_tools` with the conversation state |
| `POST /continue` | The app returns Flutter tool results with the conversation state; the loop continues |

Interactive documentation: https://boq-harness.vercel.app/docs

---

## Reliability: rate limits

The free Groq tier allows a fixed number of requests per model per day. The harness handles this:
- **Router fallback:** if the AI router call fails, keyword rules pick the model (e.g. "cost", "compare", "total" → complex).
- **Model fallback:** if the chosen model is rate-limited, the harness retries with the other model (each has its own quota).
- **Clear error:** if both are limited, the API returns `429` with *"The free AI limit was reached. Please wait a few minutes and try again."*

---

## Demo: 22 questions

The **Run Demo** button runs 22 questions covering every tool combination (single Flutter tool, single Python tool, Python + Python, Flutter + Flutter, Flutter + Python, and BOQ sheet chains up to 4 tools).

| Result | Score |
|---|---|
| Questions that used at least one tool | **22 / 22** |
| Questions that used exactly the expected tools | **21 / 22** |

In the one mismatch, the model computed a trivial multiplication itself instead of calling `area_calculator`. The system prompt was tightened afterwards.

---

## Lessons learned

- **LLMs are unreliable at arithmetic and counting.** Early on, the model counted unit-rate items wrongly from a list. Fix: the tool now returns pre-computed counts and totals, and the model only reports them.
- **Tool descriptions are prompts.** The model asked the user for rates until the `cost_calculator` description said the rates are built in.
- **Model behaviour varies run to run** (router labels, which tools get called), so answers were checked against the source data.
- **Secrets stay out of code.** The API key is read from an environment variable; GitHub push protection caught an early hardcoded key, which was removed and rotated.

---

## Project structure

```
boq_project/
├── server.py            FastAPI app: /ask, /continue, /upload-boq
├── harness.py           Tool menu, system prompt, tool-calling loop
├── router.py            Router: SIMPLE -> fast model, COMPLEX -> smart model
├── models.py            Groq client and model names
├── tools.py             quantity_estimator, cost_calculator
├── boq_reader.py        BOQ Excel reader (header detection, all sheets) + boq_file_query tool
├── fake_flutter.py      Python copies of the Flutter tools (testing only)
├── requirements.txt
├── boq_app/             Flutter app
│   └── lib/
│       ├── main.dart            Chat screen, upload, demo runner
│       ├── flutter_tools.dart   unit_converter, area_calculator, boq_sheet
│       └── demo_questions.dart  22 demo questions
└── boq_web/             Built Flutter web app (deployed to Vercel)
```

---

## Run locally

**Backend**
```bash
pip install -r requirements.txt
# create a .env file containing: GROQ_API_KEY=your_key
uvicorn server:app --reload
```
Open http://127.0.0.1:8000/docs

Test the harness without the app (uses Python copies of the Flutter tools):
```bash
python harness.py
```

**Flutter app**
```bash
cd boq_app
flutter pub get
flutter run -d chrome
```
Set `serverUrl` in `lib/main.dart` to `http://127.0.0.1:8000` for a local backend.

---

## Deployment (Vercel)

- **API:** project root, FastAPI detected from `requirements.txt` + `server.py`. Environment variable `GROQ_API_KEY`.
- **App:** `flutter build web --release`, copy `boq_app/build/web` to `boq_web/`, second Vercel project with root directory `boq_web` and preset "Other".

---

## Limitations and next steps

- Rates in `cost_calculator` are sample values; they could come from a database (e.g. Supabase) instead.
- No storage yet: uploaded BOQs are not saved. Supabase (database + file storage) would allow history, multiple projects and comparing BOQs.
- BOQs without a recognisable header row, `.xls`, PDF and scanned files are not supported yet.
- Rate-consistency checks across parts (same item, different rates) are not yet built in.
- Add automated tests and CI so broken code can't be deployed.
- Render the model's Markdown answers (tables, bold) in the app.
- Validate that dimension questions actually call `area_calculator`, and re-prompt if not.
