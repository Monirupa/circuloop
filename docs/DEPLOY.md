# Deploying CircuLoop (Render)

CircuLoop is advisory decision support. A public deployment shows the committed samples only: public Tata Steel
Form V filings (with attribution) and a SYNTHETIC test factory. It contains no private plant data, and it never connects
to plant equipment.

## What the public deployment contains
- The committed samples in `data/samples/` (public filings, OBSERVED; SYNTHETIC test data, labelled on every page).
- The energy model on the public UCI Steel Industry Energy Consumption data (DAEWOO Steel, Korea, CC BY 4.0), a
  different plant from the slag data.
- No uploads from users unless you turn them on (below). No source PDFs (`data/sources/` is not in git).

## Step by step
1. Push the branch you want to deploy to your GitHub repository (the owner decides; nothing here pushes).
2. On render.com: New > Blueprint, choose the repository; Render reads `render.yaml`.
3. Make sure the build has what it needs: `data/raw/Steel_industry_data.csv` and `models/energy_model.joblib` are
   git-ignored. Either commit them deliberately (the CSV is CC BY 4.0; check the licence note in the README) or change the
   build command to download the CSV and run `python train.py`. See README "First run".
4. Environment variables (Render dashboard > Environment):

   | Variable | Set it? | Why |
   |---|---|---|
   | `RENDER` | set by Render automatically | switches the app to hosted mode |
   | `CIRCULOOP_ALLOW_UPLOAD` | leave `0` (default) | `1` lets visitors upload files (5 MB, CSV / XLSX, 10 per hour per address, deleted after 24 hours) |
   | `ANTHROPIC_API_KEY` | only if the owner accepts the cost | without it the assistant answers offline from the APIs |
   | `CIRCULOOP_CHAT_ACCESS_CODE` | required together with the key | without it remote users only get offline answers |
   | `CIRCULOOP_HOSTED` | not needed on Render | set to `1` to test hosted mode on your own machine |

5. **Never set or commit:** the API key in `render.yaml`, in any file, in a log, in the notes or in git; a `.env` file
   (it is git-ignored); real plant data of any kind.
6. After the deploy, open `/api/platform/health`. It should show `"mode": "hosted"`, uploads disabled (unless you chose
   otherwise) and the assistant mode. It reveals no secret and no path. (`/api/health` is the old endpoint and stays
   unchanged for the regression snapshot.)

## Credit protection (assistant)
- The assistant is offline unless both `ANTHROPIC_API_KEY` and `CIRCULOOP_CHAT_ACCESS_CODE` are set; remote requests
  must send the access code in the `X-Circuloop-Access` header.
- Per-session and per-day model-call budgets, the token limit and the round limit are in `app/assistant/` and shown at
  `GET /api/assistant/status`. Keep them low on a public deployment.
- Rotate the access code if it leaks; remove the key from the dashboard to go offline immediately.

## Before every deploy
- `venv\Scripts\python.exe -I scripts\scan_secrets.py`: scans every commit on the branch and the tracked files for
  key-like strings (test canaries containing "CANARY" are allowed). It must print "no key-like strings found".
- `venv\Scripts\python.exe -m unittest discover -s tests` must pass.
