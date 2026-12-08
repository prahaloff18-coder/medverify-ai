# MedVerify AI

Medicine verification and patient-specific safety screening for the Indian
market context, built as a modular Streamlit application.

> **MedVerify AI is a screening aid, not a clinical decision system.**
> It does not authorize medicine substitution, does not give dosing advice, and
> cannot establish that a medicine is safe. Absence of a detected concern is not
> evidence of safety. Always consult the prescribing doctor or a registered
> pharmacist.

---

## 1. What the application does

MedVerify AI supports three workflows:

1. **Manual verification** — identify a prescribed medicine and a proposed
   alternative by brand name.
2. **Prescription image verification** — upload a prescription photo or PDF,
   run local OCR, correct the extracted text, and map it to catalogue records.
3. **Medicine package image verification** — read visible package text and
   structure it. This does **not** verify authenticity, manufacturing quality or
   counterfeit status.

Every verification then runs:

- a deterministic **attribute comparison** (ingredients, strength, strength
  ratio, dosage form, route, release type, salt form, concentration basis and
  product-specific formulation);
- a **patient-specific screening** pass covering allergies, current medicines,
  medical conditions and age-related label warnings;
- **evidence retrieval** from openFDA labels with source URLs, timestamps and
  coverage reporting;
- **PDF, JSON and CSV reports** that preserve the safety warnings.

## 2. Safety and honesty rules encoded in the product

- Substitution is **never** authorized. Matching attributes are explicitly
  described as an informational score, not a probability of safety or clinical
  equivalence.
- A missing warning is reported as **insufficient evidence**, never as “safe”.
- Allergy class concerns are labelled as review prompts, not confirmed
  cross-reactivity predictions.
- Interaction and contraindication screening is a **label-text screen**, not a
  comprehensive validated interaction database.
- Fuzzy and ingredient-only matches are candidates that require explicit user
  confirmation.
- The imported Indian catalogue is marked `verified = false` and
  `verification_status = unverified_imported_dataset`.
- External evidence is never fabricated. If the network is disabled or a source
  is unavailable, the report says so.
- API keys and secrets are never displayed or logged.
- Uploaded images are processed from a temporary file and deleted afterwards.

## 3. Feature completion

| Area | Status | Notes |
| --- | --- | --- |
| Manual medicine verification | Complete | Exact/normalized match; probable candidates require confirmation |
| Prescription image workflow | Complete (optional OCR) | EasyOCR + PyMuPDF; editable OCR text; manual correction supported |
| Medicine package workflow | Complete (text only) | Explicitly does not verify authenticity or counterfeit status |
| Combination-product parsing | Complete | Splits semicolon/plus/comma compositions; parses strengths and concentrations |
| Attribute comparison | Complete | MATCH / MISMATCH / NOT_VERIFIED / NOT_APPLICABLE |
| Allergy screening | Partial | Exact ingredient + small curated class list; not validated cross-reactivity |
| Interaction screening | Partial | openFDA label-text mentions; not a comprehensive interaction checker |
| Contraindication screening | Partial | Condition synonyms matched against label warnings/contraindications |
| Age-related warnings | Partial | Label-pattern extraction for pediatric/geriatric text |
| Evidence provenance | Complete | Source name, URL, retrieval time, coverage, cache |
| PDF / JSON / CSV reports | Complete | Dependency-free PDF fallback; all formats include limitations |
| Verification history | Complete | Local SQLite persistence; patient profile not stored separately |
| Settings and source status | Complete | Secrets redacted; cache maintenance |
| Automated tests | Complete | 42 tests: identification, comparison, safety, OCR/AI failure, reports, E2E |
| Indian regulatory registry integration | Not included | Requires an authoritative licensed source |
| Barcode / GTIN scanning | Not included | Data model exists; no scanner UI |
| Authentication / RBAC / multi-user | Not included | Add at deployment layer |

## 4. Project structure

```
medverify-ai/
├── app.py                      # Streamlit entry point and navigation
├── config.py                   # Environment-driven settings and safety text
├── database/
│   ├── models.py               # SQLAlchemy catalogue, evidence, sessions, audit
│   ├── db.py                   # Engine, schema creation, CSV seeding
│   ├── repository.py           # Search, persistence, history, audit
│   ├── medicines.db            # Live SQLite database (legacy + normalized tables)
│   └── import_medicines.py     # Legacy-table importer (kept for compatibility)
├── modules/
│   ├── drug_normalizer.py      # Text, ingredient, form, strength normalization
│   ├── medicine_parser.py      # Composition parsing
│   ├── medicine_intelligence.py# Conservative identification and OCR mapping
│   ├── medicine_search.py      # Backward-compatible search facade
│   ├── comparison.py           # Deterministic attribute comparison
│   ├── safety_engine.py        # Orchestrates screening and classification
│   ├── allergy_intelligence.py # Exact and curated class screening
│   ├── interaction_engine.py   # Label-text interaction mentions
│   ├── contraindication_engine.py
│   ├── evidence_engine.py      # Cached openFDA retrieval with provenance
│   ├── medgemma_engine.py      # Optional local AI + heuristic fallback
│   ├── prescription_ocr.py     # Image/PDF OCR
│   ├── medicine_ocr.py         # Package image analysis
│   └── report_generator.py     # PDF / JSON / CSV reports
├── services/                   # openFDA, RxNorm, PubChem, SIDER adapters
├── ui/                         # Dashboard, verification, comparison, safety, history, settings
├── data/
│   ├── medicines.csv           # Imported Indian medicine dataset
│   └── clinical_reference.json # Conservative screening lists (documented limits)
├── scripts/                    # Manual developer check scripts (not pytest tests)
├── tests/                      # pytest suite
├── requirements.txt
├── .env.example
└── README.md
```

## 5. Windows PowerShell setup

```powershell
cd "C:\Users\praha\OneDrive\Documents\verifymed(my)\medverify-ai"

# 1. Virtual environment
py -3.11 -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# 2. Configuration (never commit .env)
Copy-Item .env.example .env
# Edit .env only if you need to change defaults.

# 3. Initialise the normalized catalogue (idempotent)
python -m database.db

# 4. Run the application
streamlit run app.py
```

Open the URL printed by Streamlit (normally `http://localhost:8501`).

### Minimal offline setup

The application remains runnable without AI, OCR or network access:

```powershell
$env:MEDVERIFY_ENABLE_NETWORK="false"
$env:MEDVERIFY_AI_ENABLED="false"
$env:MEDVERIFY_OCR_ENABLED="false"
streamlit run app.py
```

In this mode manual verification, comparison, patient screening against the
curated lists, history and reports still work. Image workflows report that OCR
is unavailable instead of crashing.

## 6. Configuration

All configuration is read from environment variables or `.env`
(see `.env.example`). Important settings:

| Variable | Default | Purpose |
| --- | --- | --- |
| `MEDVERIFY_DB_URL` | local SQLite | SQLAlchemy database URL |
| `MEDVERIFY_ENABLE_NETWORK` | `true` | Master switch for external evidence |
| `MEDVERIFY_OPENFDA_ENABLED` | `true` | openFDA label retrieval |
| `MEDVERIFY_AI_ENABLED` | `true` | Local MedGemma extraction/explanation |
| `MEDVERIFY_OCR_ENABLED` | `true` | EasyOCR image/PDF processing |
| `MEDVERIFY_MAX_UPLOAD_MB` | `15` | Upload size limit |
| `MEDVERIFY_EVIDENCE_CACHE_SECONDS` | `86400` | Evidence cache lifetime |
| `MEDVERIFY_MEDGEMMA_MODEL_PATH` | LiteRT-LM cache | Local `.litertlm` model path |

The default MedGemma path is:

```
~/.litert-lm/cache/huggingface/litert-community/medgemma-2-e4b-it-litert-lm/medgemma-2-e4b-it.litertlm
```

If the model or LiteRT-LM runtime is missing, extraction falls back to
conservative local heuristics and every result requires human confirmation.

### Interface theme

The clinical look is defined in `.streamlit/config.toml` using native Streamlit
theme tokens: a teal accent, Inter body text, Manrope headings, JetBrains Mono
for code, and matched light and dark palettes. The appearance can be switched
from the Streamlit settings menu.

`ui/theme.py` styles only the app's own `.mv-*` components (hero, cards, badges,
status panels, source boxes) and reads the active light/dark appearance through
`st.context.theme`. It does not restyle Streamlit's private classes, so the
interface survives Streamlit upgrades.

## 7. Running tests

```powershell
.\venv\Scripts\python.exe -m pytest tests -q
```

The suite uses an isolated temporary SQLite database, disables network, AI and
OCR, and covers:

- normalization and composition parsing;
- exact, normalized, fuzzy, unknown and ingredient-only identification;
- combination products and strength/ratio comparison;
- mismatch and missing-information handling;
- exact allergy, class concern, interaction, contraindication and age warnings;
- OCR/AI failure and fallback behaviour;
- PDF/JSON/CSV report generation;
- a complete end-to-end verify → screen → persist → report → delete workflow.

Expected result: **42 passed**.

## 8. Reports

Reports contain the product details, every attribute result, screening findings,
source references, missing information and the safety limitations. They can be
downloaded from the Verification and History pages.

- **PDF** — printable summary for discussion with a clinician or pharmacist.
- **JSON** — complete structured result for audit or integration.
- **CSV** — flat section/field/value export for spreadsheets.

A report is **not** a prescription and must not be used to authorize a
substitution.

## 9. Data provenance and known limitations

- The local catalogue (`data/medicines.csv`, 1,502 records) is an imported,
  third-party Indian dataset. It is not an authoritative regulatory registry and
  is stored as unverified.
- openFDA evidence is US regulatory labelling. It may not describe the Indian
  product, its manufacturer or its exact formulation.
- RxNorm and PubChem support terminology/chemical identity only. They do not
  verify Indian brands or clinical equivalence.
- SIDER has no stable public query API; the adapter only reads a local licensed
  export and never invents adverse-reaction frequencies.
- Release type, salt form, concentration basis and product-specific formulation
  are frequently absent from the imported dataset. The comparison reports these
  as `NOT_VERIFIED` rather than assuming they match.
- Allergy class screening uses a small curated list and is not a validated
  cross-reactivity model.
- Interaction and contraindication screening is limited to retrieved label text.
- OCR accuracy depends on image quality; the UI always exposes editable text and
  requires confirmation.
- Package image analysis cannot verify authenticity, manufacturing quality or
  counterfeit status.
- No authentication, multi-user access control or audit-review workflow is
  included in this Streamlit build.
- No dosing advice is generated anywhere in the application.

## 10. Deployment guidance

For a small internal pilot:

```powershell
streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

### Hugging Face Spaces (recommended for the full app)

Hugging Face Spaces runs the Docker image with 16 GB RAM on the free CPU tier,
which is enough for PyTorch, EasyOCR and the full image workflows.

One-command deployment (creates the Space if it does not exist):

```powershell
$env:HF_TOKEN = "hf_..."   # huggingface.co/settings/tokens, write scope
.\scripts\deploy_hf_space.ps1 -Space "<username>/medverify-ai"
```

The Space is private by default; add `-Public` to make it public. The first
Docker build installs PyTorch/EasyOCR and can take 5-15 minutes.

Manual alternative: create a Space with the **Docker** SDK, copy
`space/README.md` over the Space README, then push this repository to the Space
git remote.

### Streamlit Community Cloud (hosted pilot)

The repository is ready for Streamlit Community Cloud:

1. Sign in at <https://share.streamlit.io> with the GitHub account that owns the
   private repository.
2. Choose **Create app**, then select `prahaloff18-coder/medverify-ai`, branch
   `main`, and main file `app.py`.
3. In **Advanced settings**, select **Python 3.11**.
4. No secrets are required. openFDA, RxNorm and PubChem use public endpoints, and
   the AI/OCR layers degrade gracefully when unavailable.
5. Deploy. The first build installs PyTorch and EasyOCR, so it can take several
   minutes.

Hosted-build notes:

- `packages.txt` installs the OpenCV system libraries.
- The bundled catalogue (`data/medicines.csv` and `database/medicines.db`) is
  included, so the catalogue seeds on first start.
- Cloud storage is ephemeral: saved verification history resets when the app
  restarts. Use PostgreSQL via `MEDVERIFY_DB_URL` for durable history.
- The local MedGemma model file is not in the repository, so image extraction
  uses OCR plus mandatory manual confirmation and the heuristic fallback. OCR
  models download on first use.
- There is no authentication layer; keep the app private or unlisted during a
  pilot.
- Serverless platforms such as Vercel are not supported: Streamlit needs a
  long-lived WebSocket server and writable local storage.

Before exposing the application beyond a trusted network:

1. Put it behind HTTPS and an authenticating reverse proxy (for example IIS,
   nginx + OAuth2 proxy, or a managed identity provider).
2. Move from SQLite to PostgreSQL with `MEDVERIFY_DB_URL`, and run the
   application as a non-root service account.
3. Store `.env` in a secret manager, not in the repository.
4. Disable request logging of patient content; retain only audit metadata.
5. Add backup, retention and deletion procedures for verification history.
6. Review the evidence-source licences and clinical governance requirements for
   your jurisdiction before production use.
7. Add a human review queue (the `review_tasks` table is already modelled) before
   any clinical workflow depends on the output.

## 11. Troubleshooting

| Symptom | Resolution |
| --- | --- |
| `litert_lm` / model unavailable | Install `litert-lm`, place the model at the configured path, or leave AI disabled; heuristic fallback is used. |
| OCR unavailable | Install EasyOCR/PyMuPDF, or use manual verification. The OCR reader downloads models on first use. |
| No external evidence | Check network settings and API availability. A missing source is reported as insufficient evidence, not safety. |
| Catalogue empty | Run `python -m database.db`; it seeds from `data/medicines.csv` if the normalized tables are empty. |
| Streamlit execution policy error | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the current PowerShell session. |
