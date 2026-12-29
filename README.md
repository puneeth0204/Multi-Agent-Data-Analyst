# Multi-Agent Data Analyst

Turn an English grouping question into a constrained SQLite query. Review the SQL, compare groups on a chart and check an independent Python calculation before trusting the result.

### Demo results

The included synthetic store has 240 orders. Ask **total revenue by region**.

| Region | Revenue |
|---|---:|
| North | 27,150 |
| South | 27,077 |
| East | 24,314 |
| West | 22,935 |

### Workflow

1. The cleaning stage trims whitespace, profiles columns and identifies numeric fields. It keeps duplicate rows because repeated transactions may be valid.
2. The planner turns a question into an aggregation, metric and group. The optional local model can propose the plan. Offline mode follows a fixed grammar.
3. The SQL stage binds values into an in-memory table and selects an approved aggregate. It never executes model-generated SQL. Missing group or measure values are excluded. Counts only require a group.
4. A separate Python implementation checks group membership and values within floating-point tolerance. A mismatch blocks the report.
5. The reporting stage ranks categories, highlights the range, and plots up to ten groups. Negative bars use orange and show absolute length.

The agents are specialized Python stages coordinated by one supervisor. Optional planner and reviewer agents call the same local LLM with different roles. A reviewer veto sends the question back to the offline parser. Verification checks arithmetic, not whether the model understood the question. Inspect the displayed mapping. A highest or lowest group can have ties.

## Run on Windows with VS Code

1. Install [Python 3.12](https://www.python.org/downloads/windows/) with the Windows Python launcher. [VS Code](https://code.visualstudio.com/) is optional.
2. On [this repository](https://github.com/puneeth0204/Multi-Agent-Data-Analyst), select **Code → Download ZIP**. In File Explorer right-click the ZIP and choose **Extract All**. Open the extracted folder containing `app.py`. Do not run from the compressed view.
3. Double-click `run_windows.bat` to run the tests and start the server. Alternatively open **VS Code → File → Open Folder** on that same folder. Select **Terminal → New Terminal** and run each line separately in PowerShell.

```powershell
py -3.12 --version
py -3.12 -m unittest -v
py -3.12 app.py
```

4. Wait for `OK` after 11 tests. The HTTP 400 line is the intentional malformed request test. Keep the terminal open after launching the app.
5. Open [http://127.0.0.1:8766](http://127.0.0.1:8766) in Chrome or Edge. The demo runs automatically. Use Ctrl+C in the terminal to stop the server. No pip install, account, database setup or API key is required.

### Git clone alternative

Run these lines in a PowerShell terminal in a parent folder where you want the project. This route requires [Git](https://git-scm.com/downloads).

```powershell
git clone https://github.com/puneeth0204/Multi-Agent-Data-Analyst.git
cd Multi-Agent-Data-Analyst
py -3.12 -m unittest -v
py -3.12 app.py
```

On macOS or Linux, use Python 3.12 and replace `py -3.12` with `python3`.

## Walk through the dashboard

1. Check for **240 input rows, 240 used, zero excluded and four groups**.
2. Try `average revenue by category`, `count by region`, `max units by month` and `min revenue by region`. Click **Run analysis** after each change.
3. Choose your own CSV and replace the field names in the question. For a file with columns city and price, try `average price by city`.
4. Supported offline syntax is `total|average|min|max <number column> by <group column>` or `count by <group column>`. Use plain numeric values without currency signs. Filters, joins, forecasting and causal questions are outside this version.
5. Use **Download JSON** for all result rows. The displayed table is limited to 200 groups and formatted to six decimal places.

**Load demo** resets the controls. **Download JSON** saves the report. **Print / Save PDF** opens the browser print dialog. Select Save as PDF for a shareable view of the displayed results. Review any private fields before sharing.

## Optional local AI

Install [Ollama](https://ollama.com/download) and start the desktop application. Choose a model your computer can run. For example, with an internet connection for the initial model download, stop the Python server and run in PowerShell from the project folder:

```powershell
ollama pull qwen2.5:3b
$env:LOCAL_MODEL = "qwen2.5:3b"
py -3.12 app.py
```

Open the dashboard, enable **Use local Ollama model**, then click **Run analysis**. The local endpoint receives your question, headers, the list of numeric column names and the proposed plan. Use a local model and nonsensitive data. Model availability and speed depend on your machine. If no model is configured, the request fails or the response is invalid, the app uses rules and labels the fallback. Tests simulate model responses. No live model is required for the demo.

## Code tour

| File | Responsibility |
|---|---|
| `app.py` | Local HTTP server, example loader and JSON endpoints |
| `common.py` | CSV validation, numeric parsing and optional model client |
| `engine.py` | Analysis workflow, checks and report construction |
| `dashboard.html` | Browser controls, charts, tables and downloads |
| `test_app.py` | Reproducible unit and HTTP tests |
| `samples/` | Synthetic CSV fixtures |

### Inspect the API

Keep the server running. Open another PowerShell terminal and run:

```powershell
$demo = Invoke-RestMethod http://127.0.0.1:8766/demo
$body = $demo | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8766/run -ContentType 'application/json' -Body $body | ConvertTo-Json -Depth 6
```

### Troubleshooting and scope

- If Windows cannot find `py`, check `python --version`. If it reports 3.12, replace `py -3.12` with `python`.
- If Python cannot open app.py, run `dir` and open the folder listing that file. If the port is busy, use `py -3.12 app.py --port 8866` and open the new address printed in the terminal.
- Use a comma-separated UTF-8 file with a unique header, at most 60 columns and 20,000 records per file. Keep the combined JSON request under 6 MB. No Excel workbook support. Export as CSV first.
- This is a local portfolio application for one user. Keep the server bound to loopback. It has no sign-in, hosted deployment or continuous processing. Share the repository URL with reviewers. Your local address only works on your machine.
