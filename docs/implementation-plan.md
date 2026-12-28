# Implementation plan

## 1. Starting point

When this plan was written, the working directory was empty: no existing project, no repository and nothing to migrate.
Everything here is new, so the "architectural issues" below are issues in the specification, not
in existing code.

## 2. Findings in the specification

| Finding | Decision |
| --- | --- |
| The product is called **BayesCheck**, but every listed method is frequentist. Statistically literate users will expect Bayesian output. | **Open question for the maintainer.** Either add Bayesian methods (Bayes factors for t-tests and correlations would be a natural first step), or say plainly in the README that the tool is frequentist. The README currently says it is frequentist. |
| Success `#16A34A` and warning `#D97706` have a contrast of about 3.3:1 and 3.2:1 on white, below the 4.5:1 WCAG AA level for body text. | Used for icons, dots and borders only. Text beside them uses the primary or secondary text colour, and state is never shown by colour alone. |
| Welch's t-test is in the recommendation engine but not in the list of supported tests. | Add it in Phase 4. It will be the default for two independent groups, because choosing between Student and Welch from a preliminary variance test distorts error rates. |
| Post-hoc comparisons and multiple-testing correction are not mentioned. ANOVA and Kruskal-Wallis are hard to interpret without them. | Propose Tukey HSD and Holm correction in Phase 4. |
| "Probability distributions" does not fit the dependent/grouping variable workflow. | Give it its own calculator form in Phase 3, with no dataset required. |
| Durbin-Watson needs a meaningful row order. | In Phase 5, require the user to confirm the ordering column before it runs. |
| Tests are listed in both `backend/app/tests` and `tests/`. | Backend unit and API tests live in `backend/app/tests`; whole-system tests live in `tests/e2e`. |

## 3. Architecture

```text
React interface --JSON over /api/v1--> FastAPI routes --> Services --> Pure statistics functions
                                                             |-------> SQLite metadata
                                                             '-------> Local dataset files
```

- **Routes** validate input and shape output. They contain no statistics.
- **Services** load data, apply the declared missing-value policy and record what was run.
- **Statistics, assumptions and diagnostics** are pure functions: arrays in, typed result out.
  They can be tested against SciPy and Statsmodels without a server.
- **The interface computes nothing statistical.** It displays what the API returned.
- **Module availability is derived from the routes the API actually serves**, so the interface
  cannot advertise a feature that does not exist.

## 4. Page hierarchy

```text
/                  Overview               live in Phase 1
/datasets          Dataset Explorer       live in Phase 2
  /datasets/:id      Summary, Preview, Columns, Missing values
/analysis          Statistical Analysis   Phases 3 and 4
  /analysis/new      Category, method, variables, parameters
  /analysis/:id      Result, interpretation, limitations
/assumptions       Assumption Checks      Phase 5
/recommendations   Test Recommendation    Phase 6
/diagnostics       Diagnostics            Phase 7
/reports           Reports                Phase 8
/documentation     Documentation          live in Phase 1
/settings          Settings               live in Phase 1
*                  Not found              live in Phase 1
```

Every page sits in the same shell: sidebar, top bar with breadcrumb and help, page heading,
workspace. Pages for later phases say what is coming and when, and contain no inactive controls.

## 5. Folder structure

```text
backend/
  app/
    main.py            application factory
    api/routes/        one file per resource
    core/              config, exceptions, logging, module registry
    schemas/           Pydantic request and response models
    services/          orchestration
    datasets/          reading, type detection and profiles
    storage/           SQLite metadata store and dataset files
    statistics/        Phases 3-4
    assumptions/       Phase 5
    diagnostics/       Phase 7
    tests/
frontend/
  src/
    components/        layout, shared, ui
    pages/  hooks/  services/  types/  utils/
tests/e2e/             Playwright, against the real API
docs/                  MkDocs source
```

Later packages are created in the phase that fills them; there are no empty stubs.

## 6. Technical risks

| Risk | Mitigation |
| --- | --- |
| **SciPy result details change between versions** (Anderson-Darling's p-value and critical-value interface has been in transition). | Pin exact versions, wrap each SciPy call in one function, and record package versions in every report. |
| **Python 3.11 support limits the numerical stack.** Newer NumPy releases have dropped 3.11. | One lock file, resolved for 3.11 and used on every supported version. |
| **TypeScript 7 is not yet supported by typescript-eslint.** | Stay on TypeScript 6 until it is. |
| **Untrusted files**: zip bombs and hostile XML in XLSX, encoding tricks. | Done in Phase 2: size limit while streaming, limit on expanded size and cell count, no XML entities, generated identifiers. |
| **Memory**: pandas needs several times the file size. | Limit uploads, page the preview on the server, sample points for charts and say when sampling happened. |
| **Silent handling of missing data** would undermine every result. | Each request must name a missing-value policy, and each result reports how many rows were excluded. |
| **Pressure to over-interpret p-values.** | Interpretation text comes from reviewed templates with tests that ban words such as "proves". |
| **PDF export** often needs system libraries that are awkward on Windows. | Phase 8: prefer a pure-Python generator, decided with a small trial first. |
| **No user accounts.** Anyone who can reach the port can use the API. | Bound to 127.0.0.1 by default. A public deployment is acceptable only while no user data is stored; datasets must not go public without isolation, limits and lasting storage, so they are off in production. Stated in SECURITY.md. |

## 7. Phases

| Phase | Delivers | Done when |
| --- | --- | --- |
| **1. Foundation** | API skeleton, metadata store, interface shell, Overview, Documentation, Settings, CI | All checks pass and the interface shows live API state |
| **2. Datasets** | Upload, validation, preview and profiling of CSV, TSV and XLSX files, for local use | Malformed files give clear errors; profile matches pandas |
| 3. Descriptive | Descriptive statistics, distributions, charts | Values match reference results |
| 4. Hypothesis tests | Tests, correlation, regression, effect sizes, intervals | Every method checked against SciPy or Statsmodels |
| 5. Assumptions | Normality, variance, independence | Each check carries its limitations |
| 6. Recommendation | Deterministic rules | Every rule path is tested; none depends on a p-value alone |
| 7. Diagnostics | Outliers, influence, residuals | Matches Statsmodels influence measures |
| 8. Reports | HTML, JSON, PDF | A JSON report can be re-run to the same numbers |
| 9. Hardening | Security, performance, accessibility | Limits documented and tested |
| 10. Release | Full documentation, first tagged release | A new developer can install it from the README |

Phases 1 and 2 are complete. Parquet files, and sorting or searching the preview, were considered for
Phase 2 and left out. They belong to no phase at present. Charts of the data are part of Phase 3.

Correlation and regression are not named in the original roadmap; they are placed in Phase 4.
