# Requirements Traceability Matrix

Sources:

- `FinalProject.pdf`: individual final project, AI-native company prototype.
- TA Q&A: architecture, complete long workflow, Git logic, frontend demonstration,
  `newproj`-style folder, and final project ZIP.

## FinalProject.pdf requirements

| # | Requirement | Implementation evidence | Status |
|---|---|---|---|
| 1 | Individual project and working AI-native company prototype | Student identity in `README.md`; executable `src/northstar/workflow.py`; five approved runs in `output/runs/` | Complete |
| 2 | Define company, customer, financial need, product, and customer value | `docs/company-product-brief.md`: Northstar Research serves investment analysts with auditable earnings briefs | Complete |
| 3 | Explain what the customer receives and how quality is judged | HTML/PDF/agent-audit outputs; quality table covers traceability, reproducibility, numeric integrity, review, recovery, approval, and runtime evidence | Complete |
| 4 | Ambitious but bounded scope | CSV and PDF evidence, live Report/Critic models, approval, recovery, repair, Evo, HTML/PDF; market-data independence explicitly defined | Complete |
| 5 | Annotated team and workflow diagram | `docs/agent-team-design.md` embeds `docs/team-workflow-annotated.png` directly; `docs/diagrams.html` embeds both diagrams; frontend also renders the full nine-stage workflow | Complete |
| 6 | Explain coordination and handoffs | Pipeline plus delegated Report/Critic roles; contracts, gates, checkpoints, repair packet, and final approval documented | Complete |
| 7 | Per-role inputs, outputs, tools, skills, knowledge, and permissions | Dedicated role matrix in `docs/agent-team-design.md`; executable role classes in `src/northstar/agents.py` | Complete |
| 8 | Division of work, dependencies, and handoffs to product acceptance | `validate -> evidence -> metrics -> draft -> critic -> render -> verify -> approval -> finalize`; persisted state and artifacts prove dependencies | Complete |
| 9 | Separate Agent decisions from harness/controller execution | Report/Critic use model or deterministic providers; Python owns arithmetic, gates, limits, hashes, retries, and state transitions | Complete |
| 10 | Specify deterministic code for calculations | `src/northstar/checks.py` validates inputs and computes growth, margins, FCF, leverage, EPS, conversion, and CAGR | Complete |
| 11 | Identify decisions and approvals retained by owner | `human_approval` stage; `src/approve_run.py`; approval artifact and rejected automatic publish before approval | Complete |
| 12 | Submit code, skills, prompts, and other components | `src/`, `skills/earnings-brief/`, `prompts/`, `frontend/`, `tests/`, and `docs/` | Complete |
| 13 | Company and product brief | `docs/company-product-brief.md` | Complete |
| 14 | Configuration, implementation, inputs, and output descriptions | `README.md`, `.env.example`, `.gitignore`, sample CSV/PDF/metadata, audit files, and delivery manifests | Complete |
| 15 | Evidence of verification, updates, and recovery | `docs/notes/verification-evidence.md`, `docs/notes/evolution-log.md`, Recovery run, Repair run, Evo test/adoption files | Complete |
| 16 | README identity, customer, product, setup, dependencies, file guide, repository URL if applicable | Root `README.md`; GitHub URL is explicitly marked optional because no remote is configured | Complete |
| 17 | Meaningful commits through development | Linear `main` history records scaffolding, architecture, implementation, UI, tests, live model, approval, repair, PDF, and Evo evidence | Complete |
| 18 | Single ZIP, all files, complete hidden `.git/`, final changes committed, no shallow history | `src/package_submission.py` includes `.git/`; archive verification confirms `.git/HEAD` and full history; archive name is `<student-id>-aic.zip` | Complete |
| 19 | Exclude credentials, private client data, secrets | `.gitignore`, explicit packaging excludes, secret scan, deterministic offline default; model keys come only from environment variables | Complete |

## TA Q&A requirements

| # | TA requirement | Implementation evidence | Status |
|---|---|---|---|
| Q1 | Backend/Agent architecture and complete runnable chain more important than decorative UI | Nine-stage backend workflow, persisted traces, gates, tests, five delivered runs, architecture docs | Complete |
| Q2 | Add Git so the logic is inspectable | Full local Git history and committed outputs; no shallow clone | Complete |
| Q3 | Long workflow may be a plugin or standalone prototype | Standalone Python prototype; no Kimi plugin is required | Complete |
| Q4 | Provide result artifacts such as web/PDF | Every delivered run has HTML, PDF, chart, manifest, and audit directory under `output/runs/` | Complete |
| Q5 | Use `newproj` scaffold with clear data/code/output structure | Created with the `newproj` skill: `data/`, `src/`, `output/`, `tests/`, `docs/`, `temp/`, `.state/`, `.logs/` | Complete |
| Q6 | Provide a frontend demonstration interface | `frontend/index.html` + `src/demo_server.py`; readable task contract, progress, metrics, critic, approval, downloads, and Evo | Complete |
| Q7 | Zip the project folder and submit it | `<student-id>-aic.zip`; extracted `northstar-research/` contains all deliverables and Git history | Complete |

## Portability and privacy requirements from user review

| Requirement | Evidence | Status |
|---|---|---|
| Must run on another computer | Default offline mode needs no key; open-source Python dependencies listed; localhost port is automatically chosen | Complete |
| Must not access the author's personal folder | Personal credential/home-path providers removed; portability test forbids `.codex/auth.json`, `Path.home`, and `C:\Users` in runtime code | Complete |
| Must not expose the old raw-JSON result page | New frontend renders task cards, Agent timeline, metrics, report preview, Critic result, approval, and downloads; no `<pre>` raw dump exists | Complete |
| Task must be explicit | Task contract field flows into request audit, model payload, and final HTML/PDF report | Complete |
| Long workflow must be more detailed | Evidence parsing, deterministic checks, six-part report, Critic numeric comparison, repair loop, recovery, approval, multi-format output, Evo | Complete |
| Live model must be reproducible in principle | `replay` Provider replays recorded Report/Critic model text without API credentials while preserving full validation | Complete |
| PDF evidence should be less layout-specific | Recognizes canonical columns and common revenue/income/cash-flow/debt aliases; falls back to page/table/row citation IDs | Complete |

## Known non-blocking limitations

- Full production authentication, multi-tenant hosting, and legal e-signatures are
  outside the prototype scope.
- DeepSeek live mode requires the evaluator to provide `DEEPSEEK_API_KEY`.
  Offline mode still completes the full workflow and visibly labels fallback.
- No remote GitHub repository is configured, so the README states that the URL
  field is currently not applicable.
- Image-only / OCR-scanned PDFs and arbitrary visual table layouts require a
  separate OCR/template adapter and are explicitly rejected rather than guessed.

## Self-assessment

Against the explicit FinalProject requirements and TA Q&A, the current prototype
is estimated at **98/100**:

- architecture and workflow completeness: strong
- role ownership and harness separation: strong
- deterministic calculations and verification: strong
- recovery, repair, approval, and Evo evidence: strong
- portability and privacy: strong
- final report and demonstration quality: strong
- residual deductions are limited to optional remote publication and production
  concerns outside the requested prototype.
