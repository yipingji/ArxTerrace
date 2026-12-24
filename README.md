![ArxTerrace illustrated cover with a reading terrace overlooking a valley](docs/cover.webp)

# <img src="logo.svg" width="36" height="36" align="absmiddle" alt=""> ArxTerrace

[简体中文](README.zh-CN.md) · [Installation](#installation-and-setup) · [Features](#feature-overview) · [Agent integration](#cli-and-agent-integration) · [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE)

ArxTerrace is a local-first literature manager for Linux and macOS. It imports papers from arXiv and bibliography files, organizes them by research topic, and compares papers by method or research question. Papers, reading notes, and settings remain on the local device by default.

## Installation and setup

ArxTerrace requires Linux or macOS, Python 3.10 or later (the Python 3.9 bundled with macOS Command Line Tools also passes the test suite), and a modern browser. The core application uses the Python standard library and bundled web assets. It requires no build step, account, or API key.

Download and extract the source archive, or clone the repository for Git-based updates.

```sh
git clone https://github.com/cyh-0/ArxTerrace.git
cd ArxTerrace
```

Run the command for the desired mode from the directory containing `app.py`.

| Mode | Command | Access |
| --- | --- | --- |
| Personal library | `python3 app.py` | [Open the local library](http://127.0.0.1:18744/) |
| Offline demo | `python3 demo.py` | Open the local URL printed in the terminal |
| Desktop launcher | `./install.sh` | Launch ArxTerrace from the application menu. Requires a systemd user session and `curl`. |
| macOS launcher | `./install-macos.sh` | Open **ArxTerrace** from `~/Applications` or Spotlight. Starts at login through launchd. |

**Personal library.** The first launch creates an empty library. Keep the terminal open while the server is running. Press **Ctrl+C** to stop the server. Saved records persist across restarts.

**Offline demo.** The demo contains ten fictional papers in an isolated temporary directory. It disables online imports, GPT requests, and synchronization. Press **Ctrl+C** to stop the demo and discard changes. The screenshots below use this library.

**Interface language.** Select **EN** for English or **中** for Chinese. The browser stores the preference. Switching languages preserves the original text of papers, notes, tags, and existing reports.

**Desktop service.** Stop any foreground server before running `./install.sh`. The installer creates a user service and an application menu entry. Run it again after moving the project directory. To stop the service and disable automatic startup, run `systemctl --user disable --now arxterrace.service`. This preserves the library.

**macOS.** Stop any foreground server before running `./install-macos.sh`. It writes a launchd agent to `~/Library/LaunchAgents/io.github.arxterrace.plist`, logs to `~/Library/Logs/ArxTerrace.log`, and reads optional `KEY=value` settings such as `ARXTERRACE_PORT` from `~/.config/arxterrace.env`. Run it again after moving the project directory. `./install-macos.sh --uninstall` removes the agent and the app and preserves the library. `./update.sh` restarts the agent after an update.

## Feature overview

![Research topics and reading progress in the demonstration library](docs/library.en.png)

### Paper collection

- **arXiv.** In [Add papers](http://127.0.0.1:18744/#add), enter one or more arXiv identifiers or links, separated by spaces, commas, or line breaks. Confirm to retrieve metadata. The import queue processes papers sequentially and supports retries. Abstract, PDF, and HTML links for different versions of the same arXiv paper share one record.
- **Other sources.** Enter a title and an optional HTTP or HTTPS URL in the manual form. The application saves the link without fetching the page.

### Local PDFs and highlighting

Papers added with an arXiv link are downloaded in the background right away. To download copies for papers added earlier, run `python3 arxterrace.py pdfs` once on one computer; sync brings them to the others. Set `ARXTERRACE_AUTO_PDF=0` to turn automatic downloads off. For other papers, choose **Save PDF locally** in the paper's details and pick the file. **Open PDF to highlight** opens the copy in your system PDF app (Preview on macOS), which saves highlights and notes into the file. Set `ARXTERRACE_PDF_APP=Skim` in `~/.config/arxterrace.env` to use another app on macOS. A saved copy is only overwritten when you choose **Replace**, and GPT Deep Read reads it instead of downloading the paper again.

To delete a paper, choose **Delete paper** at the bottom of its edit dialog, or select several papers and choose **Delete selected**. The paper leaves every computer that syncs the library. Its local PDF, with your highlights, moves to the macOS Trash, and the Google Drive copy to the Drive trash. **Undo** in the notice restores the paper with its notes and downloads the PDF again. Adding a deleted paper again also brings back its notes.

### Bibliography import

Choose **Add papers → [Import a bibliography](http://127.0.0.1:18744/#import)**. Select or drop a UTF-8 BibTeX, RIS or CSV export from Zotero, EndNote or another tool. Preview a single file of up to 4 MiB and 2,000 records. A CSV needs a `Title` column. The dialog includes a CSV template. Review the list and select **Import selected** to add the checked papers.

The local service reads titles, authors, dates, venues, abstracts, keywords, URLs, DOIs and arXiv IDs. It skips notes, attachments, malformed rows and existing records. It compares arXiv IDs across versions, DOIs and URLs, falling back to normalized titles when an identifier is missing. It checks again before saving. No external metadata lookup runs. If you enabled Drive sync, saved records will sync as usual.

### Classification and comparison

Library settings control the library name, start page, sort order, and custom research topics. Each line in the topic editor defines one matching rule. The following rules illustrate the format.

```text
Retrieval = retrieval, RAG, document search
Video understanding = video understanding, video QA
```

A match on any term adds the topic. Rules check titles, abstracts, modality, methods, benchmarks and tags. They apply to existing and newly imported papers. Manual topic selections take priority. Review inferred labels, especially datasets mentioned only in an abstract.

- **Library filters** combine alternatives within a facet and require a match in every active facet. Pick both LLM and VLM, then narrow the results to KV cache compression. Click a label to filter and the adjacent **×** to remove it from a paper.
- The **Related papers** view offers two rankings. Method similarity can connect an image model and a video model that both merge tokens. Research problem similarity separates tasks such as video KV cache compression and text-only LLM KV cache compression.
- **Graph** lets you intersect keywords, topics, methods, models and datasets. Select a link for a side-by-side difference. Scores reflect local metadata similarity within the selected papers. They can change when you filter the graph and do not establish a citation relationship.

![Mosaic and Prism compared on the graph, with shared benchmark and method differences](docs/graph.en.png)

## Updates and data retention

In a Git clone with an upstream branch, run `./update.sh` after saving edits and finishing active tasks. It fast-forwards a clean checkout. If the running user service belongs to this directory, the script restarts it after a change. Refresh the browser. Otherwise restart the app the same way you started it. Plain `git pull` leaves a running Python server unchanged.

Keep using the same data directory to retain papers, notes, labels, reports and settings. For a ZIP installation, stop the app before unpacking the replacement in a new folder. For a legacy `data/` or custom profile, back it up and point `ARXTERRACE_DATA_DIR` to that existing directory.

## Storage and synchronization

A fresh install normally uses `~/.local/share/arxterrace/` or `arxterrace/` under an absolute `XDG_DATA_HOME`. Check the storage section in settings for the actual directory, especially when upgrading. Set `ARXTERRACE_DATA_DIR` to choose a directory explicitly. To keep a second collection on this computer, give it a separate directory and port.

```sh
ARXTERRACE_DATA_DIR="$HOME/.local/share/arxterrace-work" ARXTERRACE_PORT=18745 python3 app.py
```

Open [the second library](http://127.0.0.1:18745/). Set `ARXTERRACE_PORT=18745` for CLI and MCP clients that should use it. Run only one server per data directory. Profiles separate collections, but anyone with local access to a running server can reach its data. Keep the service on loopback on a trusted computer. It has no account login or public hosting mode.

| In the data directory | Contents | Built-in sync |
| --- | --- | --- |
| `events/` | Paper records and edits, including notes, stars and reading progress | When enabled |
| `settings.json` | Library name, default view, sort order and topic rules | Local only |
| `readings/` | Saved GPT reports and supporting excerpts | Local only |
| `citations.json` | Citation counts from Semantic Scholar, refreshed daily | Local only |
| `pdfs/` | Paper PDFs saved locally, with your highlights and notes | When enabled. A copy changed on one computer replaces the other; if both changed, both are kept and the other version goes to `pdfs/conflicts/`. A copy is deleted only with its paper Set `ARXTERRACE_PDF_SYNC=0` to keep PDFs local |
| `drive.json` | Optional remote folder configuration | Local only |

For a backup, stop the service and copy the **whole data directory** to a private location. Keep that directory outside your source tree. Browser preferences such as language and panel width live in the browser.

### Optional Google Drive sync

Configure your own remote with `rclone config` and create a private folder for this collection. Check inherited sharing permissions first. Place a file named `drive.json` in the active **data directory**, substituting your remote and folder for this example.

```json
{"root": "gdrive:Research/Papers"}
```

Restart the server. Each device sharing this collection needs its own local directory and access to the same remote folder. Give unrelated libraries separate remote folders. No spreadsheet is required.

Sync uploads existing records and edit history, including previous versions of notes. Undo creates another edit. The service checks for changes after saves and every three minutes. Offline edits are merged when possible. Review overlapping note edits when they appear together. For competing changes to one field, the later event wins. To pause sync, start with `ARXTERRACE_NO_SYNC=1 python3 app.py` or put `ARXTERRACE_NO_SYNC=1` in `~/.config/arxterrace.env` and restart the user service.

<a id="agent"></a>

## CLI and agent integration

Start the library server first. The following commands use the default port and run from the project directory in a separate terminal.

```sh
python3 arxterrace.py add 1706.03762 1810.04805
python3 arxterrace.py search "Attention Is All You Need"
python3 arxterrace.py search --model LLM --dataset "LongBench v2"
python3 arxterrace.py venue      # fill in where preprints were published; --force rechecks all
python3 arxterrace.py citations  # refresh citation counts now; --force ignores the daily cache
```

New arXiv imports record a short venue such as "ICLR 2025" from the authors' arXiv comments or journal reference, then from an exact-title DBLP match. Statements that a paper is only submitted or under review are ignored, and `venue` never overwrites a venue you entered.

GPT uses Codex's default model with low effort for questions and medium for deep reading. Set `ARXTERRACE_MODEL`, `ARXTERRACE_CHAT_EFFORT` or `ARXTERRACE_READ_EFFORT` (minimal, low, medium, high, xhigh) in `~/.config/arxterrace.env` to change them.

`add` saves records. `search` prints the shortest unique ID prefix of at least ten characters in its first column. Substitute a returned prefix for `SHORT_ID` to preview a manual edit.

```sh
python3 arxterrace.py tag --dry-run SHORT_ID "Multi-head attention"
```

Omit `--dry-run` only when you intend to save. **CLI tagging can restore a keyword you previously dismissed.** For automated additions, prefer the MCP interface, which rejects an entire keyword request if it contains a dismissed term.

Configure an MCP client to launch the following command via standard input and output. Replace the script path with an absolute path on your computer.

```sh
python3 /absolute/path/to/ArxTerrace/mcp_server.py
```

The default tools are `search_papers`, `get_paper` and `list_categories`. They return research metadata and omit personal notes, stars and reading status. Results can reach the model behind your client. The tools cannot import papers or retrieve PDF bodies.

To permit additions, pass `--allow-write` to the script and restart the client. This adds `append_tags` and `append_categories`. Use the full `id` and latest `revision` from `get_paper`. After a conflict, fetch the paper again and review what changed before retrying. See [the agent workflow](CONTRIBUTING.md#working-with-an-agent) for evidence checks and [MCP setup](MCP.md) for example messages.

## Optional GPT features

Both features use a local Codex installation signed in with ChatGPT and consume that account's allowance. Use them only for material you can share with the model.

- **Ask GPT** sends the selected research metadata and recent conversation. You choose whether to save suggested keywords.
- **GPT Deep Read** sends the title, existing keywords and text extracted from an arXiv PDF or a file you select. It generates a report in your selected language covering methods, experiments, results, limitations and reproduction. Select up to 12 papers and leave the tab open while they run. Up to five new keywords per paper can be saved automatically and synced. Check the cited pages and use the undo action in the fresh report if needed. The application checks each quotation against the cited page. Verify that the proposed keywords describe the paper’s own contributions.

Neither feature sends the contents of your notes automatically. Keywords saved from note hashtags count as shared metadata. Reports stay on this computer, and the app does not retain the PDF. Reopening a saved report reuses the original text and language.

PDF reading requires `pdftotext`: `brew install poppler` on macOS, or `poppler-utils` and `util-linux` (for `prlimit`) on Debian and Ubuntu. Without `prlimit`, the same CPU and output limits are applied through Python's `resource` module. Use a PDF with a text layer, up to 32 MiB. Extraction is limited to 4 MiB of text. The report flags excerpts for documents exceeding 140,000 characters or 500 pages of text.

## Development

See [Contributing](CONTRIBUTING.md) for isolated tests, project structure and guidance for maintainers and agents. ArxTerrace is distributed under the [MIT license](LICENSE).
