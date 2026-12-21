![ArxTerrace illustrated cover with a reading terrace overlooking a valley](docs/cover.webp)

<img align="right" width="132" src="docs/logo.webp" alt="ArxTerrace logo">

# ArxTerrace

[中文首页](README.md) · [中文使用指南](docs/guide.zh-CN.md) · [MCP guide in Chinese](MCP.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

ArxTerrace is a local-first paper library for Linux. Collect papers from arXiv, organize them by research topic and compare methods across fields. A paper can belong to several topics while keeping its own reading status, notes and keywords.

## Try the demo

Unpack the source archive and open a terminal in its directory or use the Git commands below for easier updates. You need Linux, Python 3.10 or newer and a modern browser. The core app uses the Python standard library and needs no build step, account or API key.

```sh
# Skip these two lines if you already unpacked the source archive.
git clone https://github.com/cyh-0/ArxTerrace.git
cd ArxTerrace
python3 demo.py
```

Open the address printed in the terminal. The demo runs on a temporary port with ten fictional papers. Choose **EN** for English, select **Graph**, choose *Mosaic* and click *Prism* in the related papers to compare how two methods handle a video cache budget. You can also edit a note and try the filters.

The demo uses a separate temporary directory and disables arXiv imports, GPT and sync. Press **Ctrl+C** to stop it and discard the edits. Both screenshots on this page use the demo.

## Start your own library

```sh
python3 app.py
```

Open [ArxTerrace on this computer](http://127.0.0.1:18744/). Keep the terminal open while using the app. Press **Ctrl+C** to stop it. Saved records will be there the next time you start the server.

1. Select **EN** in the header for English or **中** for Chinese. The browser remembers the choice. Switching languages preserves the text of your papers, notes and custom labels.
2. A fresh profile starts empty. Click the example paper to preview its link, or [add papers](http://127.0.0.1:18744/#add) and paste `1706.03762`. Confirm to fetch the metadata from arXiv. For offline entry, use the manual form.
3. To import a batch, paste several arXiv links or identifiers separated by spaces, commas or newlines. The queue processes one at a time. Close the dialog to keep browsing and use the progress button to retry failures.
4. Open library settings to name the library, pick a start page and sort order, or check where the files are stored.

arXiv abstract, PDF and HTML links for the same identifier share one record across revisions. Import reads the current abstract page and leaves an existing record alone. For other sites, paste one HTTP or HTTPS link and enter the title yourself. The app stores the link without fetching that website.

**Optional desktop launcher.** On a systemd desktop, stop the foreground server and run `./install.sh` from the location where you intend to keep the app. It installs a user service and application menu entry, then starts the service. The launcher uses `curl` and opens the default local address. Run the installer again if you move the folder. To stop the service and disable automatic startup while keeping your files, run `systemctl --user disable --now arxterrace.service`.

## Import a bibliography

Choose **Add papers → [Import a bibliography](http://127.0.0.1:18744/#import)**. Select or drop a UTF-8 BibTeX, RIS or CSV export from Zotero, EndNote or another tool. Preview a single file of up to 4 MiB and 2,000 records. A CSV needs a `Title` column. The dialog includes a CSV template. Review the list and select **Import selected** to add the checked papers.

The local service reads titles, authors, dates, venues, abstracts, keywords, URLs, DOIs and arXiv IDs. It skips notes, attachments, malformed rows and existing records. It compares arXiv IDs across versions, DOIs and URLs, falling back to normalized titles when an identifier is missing. It checks again before saving. No external metadata lookup runs. If you enabled Drive sync, saved records will sync as usual.

## Update without losing papers

In a Git clone with an upstream branch, run `./update.sh` after saving edits and finishing active tasks. It fast-forwards a clean checkout. If the running user service belongs to this directory, the script restarts it after a change. Refresh the browser. Otherwise restart the app the same way you started it. Plain `git pull` leaves a running Python server unchanged.

Keep using the same data directory to retain papers, notes, labels, reports and settings. For a ZIP installation, stop the app before unpacking the replacement in a new folder. For a legacy `data/` or custom profile, back it up and point `ARXTERRACE_DATA_DIR` to that existing directory.

## Organize and compare papers

![Six research topics and four papers in progress in a fictional library](docs/library.en.png)

Add one rule per line under custom topics in settings. For example, try these two topics.

```text
Retrieval = retrieval, RAG, document search
Video understanding = video understanding, video QA
```

A match on any term adds the topic. Rules check titles, abstracts, modality, methods, benchmarks and tags. They apply to existing and newly imported papers. Manual topic selections take priority. Review inferred labels, especially datasets mentioned only in an abstract.

- **Library filters** combine alternatives within a facet and require a match in every active facet. Pick both LLM and VLM, then narrow the results to KV cache compression. Click a label to filter and the adjacent **×** to remove it from a paper.
- **Related papers** offers two rankings. Method similarity can connect an image model and a video model that both merge tokens. Research problem similarity separates tasks such as video KV cache compression and text-only LLM KV cache compression.
- **Graph** lets you intersect keywords, topics, methods, models and datasets. Select a link for a side-by-side difference. Scores reflect local metadata similarity within the selected papers. They can change when you filter the graph and do not establish a citation relationship.

![Mosaic and Prism compared on the graph, with shared benchmark and method differences](docs/graph.en.png)

## Keep libraries separate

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
| `drive.json` | Optional remote folder configuration | Local only |

For a backup, stop the service and copy the **whole data directory** to a private location. Keep that directory outside your source tree. Browser preferences such as language and panel width live in the browser.

### Optional Google Drive sync

Configure your own remote with `rclone config` and create a private folder for this collection. Check inherited sharing permissions first. Place a file named `drive.json` in the active **data directory**, substituting your remote and folder for this example.

```json
{"root": "gdrive:Research/Papers"}
```

Restart the server. Each device sharing this collection needs its own local directory and access to the same remote folder. Give unrelated libraries separate remote folders. No spreadsheet is required.

Sync uploads existing records and edit history, including previous versions of notes. Undo creates another edit. The service checks for changes after saves and every three minutes. Offline edits are merged when possible. Review overlapping note edits when they appear together. For competing changes to one field, the later event wins. To pause sync, start with `ARXTERRACE_NO_SYNC=1 python3 app.py` or put `ARXTERRACE_NO_SYNC=1` in `~/.config/arxterrace.env` and restart the user service.

## CLI and agent access

Start the library server first. In a second terminal in the source directory, try these commands against the default port.

```sh
python3 arxterrace.py add 1706.03762 1810.04805
python3 arxterrace.py search "Attention Is All You Need"
python3 arxterrace.py search --model LLM --dataset "LongBench v2"
```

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

## Optional GPT assistance

Both features use a local Codex installation signed in with ChatGPT and consume that account's allowance. Use them only for material you can share with the model.

- **Ask GPT** sends the selected research metadata and recent conversation. You choose whether to save suggested keywords.
- **GPT Deep Read** sends the title, existing keywords and text extracted from an arXiv PDF or a file you select. It generates a report in your selected language covering methods, experiments, results, limitations and reproduction. Select up to 12 papers and leave the tab open while they run. Up to five new keywords per paper can be saved automatically and synced. Check the cited pages and use the undo action in the fresh report if needed. The app verifies that the quote occurs on the cited page. You still need to judge whether the term describes the paper's own work.

Neither feature sends the contents of your notes automatically. Keywords saved from note hashtags count as shared metadata. Reports stay on this computer, and the app does not retain the PDF. Reopening a saved report reuses the original text and language.

PDF reading requires `pdftotext` and `prlimit`, available from `poppler-utils` and `util-linux` on Debian and Ubuntu. Use a PDF with a text layer, up to 32 MiB. Extraction is limited to 4 MiB of text. The report flags excerpts for documents exceeding 140,000 characters or 500 pages of text.

## Development

See [Contributing](CONTRIBUTING.md) for isolated tests, project structure and guidance for maintainers and agents. ArxTerrace is distributed under the [MIT license](LICENSE).
