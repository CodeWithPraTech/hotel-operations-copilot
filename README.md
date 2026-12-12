# Hotel Operations Copilot

A portfolio project for hotel operations managers. It turns historical guest reviews into a monthly list of hotels to investigate, then shows the reported issues, supporting evidence and practical follow-up.

**[Open the live dashboard](https://hotel-operations-observatory-july-2017.loginwithpratikpatil.chatgpt.site/)**. The latest complete reporting month is **July 2017**, with **20 properties**, **1,646 reviews** and **6 High-priority hotels** for August follow-up.

- [Data and architecture](#data-and-architecture)
- [Extract review features](#extract-review-features)
- [Score the next month with Ridge regression](#score-the-next-month-with-ridge-regression)
- [Explain results with two agents](#explain-results-with-two-agents)
- [Walk through the dashboard](#walk-through-the-dashboard)
- [Run the project locally](#run-the-project-locally)

## Data and architecture

The original Booking.com dataset has **515,738 rows**. The cleaning notebook removes **526 duplicate rows** and retains **515,212 reviews** across **1,494 name-and-address property pairs**. It standardizes dates to `YYYY-MM-DD`, handles blank values and review placeholders, and keeps a source record reference for tracing excerpts. Reviews span **4 August 2015 through 3 August 2017**. The analysis excludes the partial boundary months. [Original dataset](https://www.kaggle.com/datasets/jiashenliu/515k-hotel-reviews-data-in-europe) · [Cleaning notebook](notebooks/01_data_cleaning_and_analysis.ipynb)

The pilot selects the 20 hotels with the most reviews in September–November 2015. It uses **48,584 numerical ratings** across complete pilot months and a reproducible sample of **5,377 reviews** for text analysis. The text sample is capped at 12 reviews per hotel per month. Each hotel-month row keeps the rating and text denominators separately.

```mermaid
flowchart LR
    A["Source CSV"] --> B["01 · Clean and audit"]
    B --> C["02 · Score counts and text categories"]
    C --> D["03 · Build rolling features and fit Ridge"]
    C --> E["Review excerpts with source IDs"]
    D --> F["Monthly scores and quarter-end snapshots"]
    F --> G["Quarterly notebook agents"]
    E --> G
    G --> H["Quarterly briefs for the operations team"]
    F --> I["Static dashboard export"]
    E --> I
    I --> J["Public dashboard and action playbook"]
```

| File or artifact | Purpose |
|---|---|
| [01 · Data cleaning and analysis](notebooks/01_data_cleaning_and_analysis.ipynb) | Clean data, validate dates and scores, identify properties |
| [02 · Semantic review features](notebooks/02_semantic_review_features.ipynb) | Extract theme and sentiment labels, monthly counts and passage evidence |
| [03 · Monthly risk and quarterly actions](notebooks/03_monthly_risk_and_quarterly_actions.ipynb) | Fit Ridge in chronological order, test it against a baseline and produce quarterly briefs |
| [Dashboard export](hotel-ops-dashboard/refresh.py) and [browser code](hotel-ops-dashboard/dist/app.js) | Prepare the static review snapshot, rank hotels and display evidence and follow-up |
| [Stakeholder presentation](presentations/Hotel_Operations_Copilot_Stakeholder.pptx) | Walk through the business case, score and agent explanations |

## Extract review features

```mermaid
flowchart TD
    A["Sample reviews by property and month"] --> B["Split both review fields into passages"]
    B --> C["MiniLM encodes each passage as a vector"]
    C --> D["K-means discovers 72 clusters in early history"]
    D --> E["Select representative passages and six targeted examples"]
    E --> F["Local Qwen labels theme and sentiment"]
    C --> G["Match each passage to the nearest labeled representative"]
    F --> G
    G --> H{"Cosine similarity at least 0.52?"}
    H -->|Yes| I["Count unique review, theme and sentiment combinations"]
    H -->|No| J["Retain as unfamiliar evidence for review"]
    I --> K["27 monthly counts per hotel"]
```

The quantized MiniLM encoder runs locally through ONNX Runtime. K-means learns its clusters using early discovery passages through February 2016. The nine dashboard themes are fixed for comparison across months. They are **cleanliness, maintenance, staff service, Wi-Fi, noise, room comfort, food, location and access, and other**.

LangChain calls Qwen3 4B through Ollama. The model reads representative text and returns a theme plus **positive**, **negative** or **neutral** sentiment in a fixed JSON schema. A new passage generally inherits the closest representative’s label. For example, an illustrative review saying “Helpful staff, but the room was dirty” could yield `staff_service__positive` and `cleanliness__negative`. The notebook also supports direct Qwen labeling of sampled passages via `HOTEL_POLARITY_MODE=direct`.

The code counts each review–theme–sentiment combination once and retains passage text, similarity and source record ID. One review can contribute to several columns. Embedding similarity can miss negation or confuse related topics, so the excerpts remain available for a human to verify.

### Three-month aggregation

For each hotel and reporting month, sum the current month and the two preceding months before computing ratios. Let `T` be the total accepted mentions across all 27 columns. Let `P`, `N` and `U` be positive, negative and neutral counts for one theme.

| Metric | Formula | Used by |
|---|---|---|
| Theme share | `(P + N + U) / T` | Ridge |
| Sentiment balance or delta | `(P - N) / T` | Ridge and Agent 1 |
| Negative theme share | `N / T` | Agent 2 and dashboard |
| Text coverage | Sampled reviews with an accepted label ÷ sampled reviews | Ridge and evidence checks |

For Shaftesbury in April–June, 4 of 49 accepted mentions concerned cleanliness, all negative. Cleanliness share was **8.2%**, the sentiment balance was **−8.2%**, and the negative share was **8.2%**. The 49 mentions are distinct from the **114 rated reviews** used for the three-month low-rating share.

## Score the next month with Ridge regression

### Exact inputs

The row at the end of month `t` represents one hotel. It has **22 Ridge inputs**.

| Feature | Columns | Calculation |
|---|---:|---|
| `last_bad_share` | 1 | Current month’s ratings below 6 ÷ current month’s ratings |
| `improvement` | 1 | Prior month’s low-rating share minus the current month’s share |
| `bad_share_3m` | 1 | Low ratings over three months ÷ all ratings over those months |
| `text_coverage` | 1 | Share of sampled reviews with at least one accepted label across three months |
| `<theme>_share` | 9 | One share per theme |
| `<theme>_delta` | 9 | One sentiment balance per theme |

Eligibility requires at least 10 ratings in the current month, 30 across three months, 12 accepted mentions, 40% text coverage and a defined month-over-month rating trend. Hotel name, date and record IDs identify rows. The nine negative-share measures support explanations.

### Training target and timing

The project predicts a **business-defined priority measure**. Each completed month has an observed priority, calculated from decimal shares.

```text
within-month improvement = prior month low-rating share − current month low-rating share
trend penalty            = clip(0.5 − within-month improvement, 0, 1)
observed priority        = 100 × (0.70 × current low-rating share + 0.30 × trend penalty)
training target at t     = observed priority for month t + 1
```

A lower share of ratings below 6 reduces the score. Improvement relative to the preceding month also reduces the trend penalty. The **70/30 policy weights** define the target. The **22 model coefficients** are learned from the historical training rows.

```mermaid
flowchart LR
    A["April–June features"] --> B["As of June 30"]
    C["Earlier features and outcomes observed by June 30"] --> D["Fit scaler and Ridge"]
    B --> E["Apply fitted scaler and predict"]
    D --> E
    E --> F["July priority on a 0–100 scale"]
    G["July ratings close"] --> H["Calculate July observed priority"]
    F --> I["Measure forecast error"]
    H --> I
```

The notebook refits at each monthly cutoff with an expanding training history. An earlier training row can enter the fit once its following month is observed and contains at least 10 ratings. The latest July 2017 feature row produces an **August priority forecast**. August contains only three days, so it cannot provide a complete evaluation month.

### Fit, prediction and risk bands

`StandardScaler` learns the feature means and standard deviations from training rows. Ridge searches for coefficients that minimize squared prediction error plus `10 × sum(coefficient²)`. The penalty controls large weights when features move together, as the latest month’s low-rating share and the three-month share often do.

```text
standardized feature = (feature value − training mean) / training standard deviation
raw prediction       = intercept + sum(coefficient × standardized feature)
displayed score      = clip(raw prediction, 0, 100)
```

| Score | Display |
|---|---|
| Below 20 | Low |
| 20 to below 30 | Medium |
| 30 or above | High |
| Missing score or below evidence requirements | Insufficient evidence |

For **Shaftesbury Premier London Paddington**, Ridge estimated **39.8 / 100** at the June 2017 cutoff. The fitted prediction can be reconstructed from these rounded contributions.

| Component | Priority points |
|---|---:|
| Intercept at the training feature means | 25.61 |
| Three-month low-rating share of 36.8% | +8.19 |
| June low-rating share of 37.8%, or 14 of 37 | +4.41 |
| All other features combined | +1.59 |
| **July prediction** | **39.80** |

These contributions describe how the fitted model used its inputs. Cleaning, staffing and other causal explanations require a separate investigation. The scale represents business priority points.

**Backtest.** Across 76 eligible hotel-months from March–June 2017 decision cutoffs, Ridge gave **4.14 points mean absolute error**. The persistence baseline, which repeats the current month’s observed policy score, gave **5.14 points**. This tests forecasts against the constructed priority measure. The labels, escalation thresholds and value to managers still need separate validation.

## Explain results with two agents

The quarterly notebook runs two bounded analysis steps for the four highest-scoring hotels in the selected quarter. Python calculates distances, ratios and evidence thresholds. Both steps use the same local Qwen model with different instructions and JSON contracts. LangChain passes only the prepared payload. The wrapper validates the model response against a JSON schema before caching it.

```mermaid
flowchart TD
    A["Top four hotels at quarter end"] --> B["Agent 1 · Pattern check"]
    A --> C["Agent 2 · Issue change and action"]
    B --> D["Python compares nine deltas with past band profiles"]
    D --> E["Qwen receives nearest band, distances and match status"]
    E --> F["Audit question for the analyst"]
    C --> G["Python compares adjacent quarters and retrieves evidence"]
    G --> H["Qwen receives issue shares and review excerpts"]
    H --> I{"Evidence supports the candidate change?"}
    I -->|Yes| J["Report change and propose a check"]
    I -->|Unclear| K["Contact or visit and verify a specific report"]
    F --> L["Quarterly JSON and Markdown brief"]
    J --> L
    K --> L
```

### Agent 1 checks the historical pattern

- **Input to Python** is the hotel’s assigned risk band, nine sentiment balances and earlier scored hotel-month rows from other properties.
- **Comparison** takes the median of each feature in each band and computes the Euclidean distance from the current hotel to those profiles. A band needs at least five examples. The closest profile is compared with the assigned band.
- **Input to Qwen** is the hotel name, assigned band, closest band, distances by band and status `similar`, `different` or `insufficient comparisons`.
- **Output** combines the numerical comparison with one audit question. A profile mismatch stays visible in the brief and leaves the Ridge prediction intact.

For Shaftesbury, the assigned band was **High**. The distances were **High 0.1497**, **Medium 0.1787** and **Low 0.2566**, so the check returned **similar**. Britannia’s June profile was closer to Medium even though Ridge assigned High. The profiles use nine text inputs. Ridge also uses ratings, coverage and theme shares.

### Agent 2 checks which issues changed

- **Input to Python** is the selected hotel, cutoff, current and prior three-month summaries, and the review passage evidence. The two periods are adjacent and non-overlapping.
- **Candidate selection** checks eligible periods, looks for at least a 2 percentage point movement and requires at least 3 distinct supporting reviews in the period with more negative mentions. The notebook selects the largest qualifying increase and decrease and takes up to two excerpts per direction.
- **Input to Qwen** is the hotel name and the candidate themes, prior and current percentages, and review IDs, dates and excerpts.
- **Output** uses the fields `focus_supported`, `recovery_supported` and `action`. The notebook retains supported results in the brief. If evidence is thin, it recommends a call or visit and can retrieve a specific low-rated review for a targeted check.

Shaftesbury’s negative cleanliness share rose from **1/43 (2.3%)** to **4/49 (8.2%)** between January–March and April–June. The cited guest accounts describe dirty, dusty and damp room conditions. The brief proposes asking housekeeping to inspect the reported conditions, record its findings and check the same measure next quarter. A decrease in complaints signals a change in sampled feedback. Hotel records can confirm what the property actually changed.

The separate emerging issue queue retains low-similarity text. A limited set of urgent phrases can flag a potentially serious report for prompt human verification. Novelty and severity are tracked separately.

## Walk through the dashboard

1. Open the [live dashboard](https://hotel-operations-observatory-july-2017.loginwithpratikpatil.chatgpt.site/) and pick **July 2017** under **Reporting month**. The cards show the number of properties, High-priority hotels for August, review volume and the share scoring below 6.
2. Choose **High** in the priority filter and select [Britannia International Hotel Canary Wharf](https://hotel-operations-observatory-july-2017.loginwithpratikpatil.chatgpt.site/?month=2017-07&hotel=185). The property brief shows **40.1 / 100** for August and **55 of 145 July ratings below 6 (37.9%)**.
3. Check **Monthly priority trend**. Each bar is the score produced at that month’s close for the following month. Switch the reporting month to compare snapshots.
4. Under **Issues guests reported**, select **Wi-Fi**. For the May–July window, 5 of 35 classified mentions were negative Wi-Fi mentions, or **14.3%**. Its share rose by **14.3 percentage points** from February–April. The excerpts describe guests reporting charges for in-room access.
5. Read **Recommended follow-up**. Ask reception to check the Wi-Fi terms that guests were quoted and test access in the cited rooms. Review **Signs of improvement** and the coverage note before deciding whether to visit or contact the property.
6. Under **Hotels to contact about Wi-Fi**, compare the three peer cases. Each card shows when negative mentions appeared, when they fell, and the counts and shares for both periods. **View peer results** opens the same issue for that property. Ask the peer manager what changed and how they verified the result.

### Example peer follow-up for Wi-Fi

Open the [Britannia Wi-Fi example](https://hotel-operations-observatory-july-2017.loginwithpratikpatil.chatgpt.site/?month=2017-07&hotel=185&issue=wifi) to see the matches available at the July 2017 cutoff.

| Property to contact | Earlier Wi-Fi complaints | Later Wi-Fi complaints |
|---|---|---|
| Hilton London Metropole | May–Jul 2016 · 4 of 41 mentions (9.8%) | Aug–Oct 2016 · 1 of 42 (2.4%) |
| Millennium Gloucester Hotel London | Aug–Oct 2016 · 3 of 46 mentions (6.5%) | Nov 2016–Jan 2017 · 0 of 46 (0.0%) |
| Copthorne Tara Hotel London Kensington | Apr–Jun 2016 · 4 of 48 mentions (8.3%) | Jul–Sep 2016 · 1 of 47 (2.1%) |

The percentages use all classified mentions in each period. Ask each manager whether the earlier complaints concerned room access, connection quality, or the price guests were quoted. Then ask what changed between the two periods, how they verified the result, and whether the same change could work at your hotel.

The site serves a historical snapshot using static HTML, CSS and JavaScript. The browser reads exported Ridge scores, issue changes, and short review excerpts from `dist/data.js`. The dashboard’s follow-up text comes from a fixed playbook applied to the strongest qualifying increase. The two agent outputs belong to the separate offline quarterly notebook and its generated briefs. To see the **June agent example** alongside the dashboard, open notebook 03 and view [Shaftesbury at the June cutoff](https://hotel-operations-observatory-july-2017.loginwithpratikpatil.chatgpt.site/?month=2017-06&hotel=1246).

Peer cases use the selected issue theme and only compare windows that end by the selected reporting month. Both three-month windows require at least 12 classified mentions and 40% text coverage. An earlier window must have at least three negative mentions of that theme. The later window must have fewer negative mentions and a drop of at least two percentage points in negative share. The dashboard keeps the strongest example per distinct peer hotel and displays up to three by largest drop. The review data show an observed change in feedback. The property manager can explain and verify any operational change.

## Run the project locally

Use Python 3.10+ and [Ollama](https://ollama.com/). The initial run downloads the dataset and model weights. The pipeline then runs locally.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-risk.txt
ollama pull qwen3:4b
.\.venv\Scripts\python.exe scripts/download_data.py
```

Run notebooks **01, 02 and 03** in order with the project Python environment in VS Code or Jupyter. On Windows, the existing [notebook runner](scripts/run_risk_notebook.ps1) can run notebooks 02 and 03 after notebook 01 has written the cleaned CSV. Set `HOTEL_REPORT_MONTH` to replay an available quarter-end report.

Notebook 02 writes `monthly_counts.csv` and `passage_evidence.csv.gz`. Notebook 03 writes `hotel_monthly_scores.csv`, `quarter_end_scores.csv`, `backtest_summary.csv`, `emerging_issue_queue.csv` and the dated quarterly brief. These are under `data/processed/hotel_risk/`.

```powershell
.\.venv\Scripts\python.exe hotel-ops-dashboard/refresh.py
.\.venv\Scripts\python.exe -m http.server 8741 --directory hotel-ops-dashboard/dist
```

Open [the local dashboard](http://127.0.0.1:8741/) after starting the server. The repository contains the code and presentation. Review files, notebook execution outputs, downloaded models, caches and the generated browser data stay local and can be recreated from the source dataset.
