# Ready for CAD

Finds where an engineering project's drawings, parts lists and 3D model disagree, and answers questions with the document, revision and page.

**Live demo: https://readyforcad.31-220-73-205.sslip.io** (no login) · [48-second film](https://readyforcad.31-220-73-205.sslip.io/#film)

[![Frame from the film](src/rfcad/desk/web/media/film.webp)](https://readyforcad.31-220-73-205.sslip.io/#film)

The demo project is the head end of a transfer conveyor, CV-204. All of its documents are made up for this demo. Six mistakes were planted in them.

## What it does

| Part | How |
|---|---|
| Cross-check | Reads drawing numbers, revisions, dimensions and parts lists from PDF, DXF, a scanned drawing and a STEP model, then compares them. Fixed rules only. Each difference goes to the responsible engineer; nothing is corrected automatically |
| Ask | Claude answers from the approved documents. Code looks up every quote on the page it names. If sources disagree, or the answer is not there, the app says so |
| New revision | Number and revision are read from the title block. A lead approves it, the checks run again, and the app lists what cleared and what is new |
| Access and log | Access by project, an issue log with notes, a Word report, a CSV for Sheets or Excel, and an optional webhook for n8n, Make or Apps Script |
| Gearbox design | A written brief becomes a calculation, 2D drawings (DXF, PDF), a 3D model (STEP) and a Word report. The app is in English; design notes are in [docs/gearbox.vi.md](docs/gearbox.vi.md) (Vietnamese). [Film](src/rfcad/desk/web/media/gear-film.mp4) |

## Test results

Run on 18 December 2026 with `claude-opus-5-5`, on the made-up documents above:

| Test | Result |
|---|---|
| Drawing set with six planted mistakes | 61 checks, those 6 found, no others |
| Same set without the mistakes | 60 checks, none found |
| 30 questions: status, citation and value | 30 of 30 |
| 6 further questions, not used while building | 6 of 6 |
| Time for one answer | median 2.9 s, longest 7.2 s |

The set is small, and the same person wrote the documents and the questions. These numbers do not predict results on real project files.

## Run it

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/). The scan is read with RapidOCR, installed with the other packages.

```bash
uv sync --extra desk
uv run --extra desk python -m rfcad.desk sample   # write the sample project
uv run --extra desk python -m rfcad.desk build    # read it and prepare the site
uv run --extra desk python -m rfcad.desk serve    # http://127.0.0.1:8770
uv run --extra desk pytest
```

Without a model the app replays recorded answers, labelled as recorded. That is how the public demo runs. `DESK_LIVE=1` asks Claude through a signed-in Claude CLI, and `python -m rfcad.desk eval` repeats the question test.

Deploy with Docker and nginx: `deploy/push.sh <ssh-host>`. The container runs as a non-root user with a read-only file system.

## Limits

- Not connected to Google Drive, Google Sheets, ProSteel, Navisworks or SolidWorks. It reads exported PDF, DXF and STEP files. It does not read DWG.
- The extraction rules fit the layout of the sample drawings. Another company's title block and parts list need their own rules and tests.
- People are chosen from a menu in the demo. Real use needs a company login.
- Gearbox design covers one-stage spur reducers: 0.5 to 30 kW, 500 to 3000 rpm, ratio 2 to 6. Its tables have not been checked against the standards, and housing strength, heat and lubrication are not calculated.
- An engineer must check every result before it is used.

## Third-party

three.js 0.170.0 (MIT) is in `src/rfcad/vendor/three`. The Barlow fonts use the SIL Open Font License.
