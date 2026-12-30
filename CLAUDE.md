# DeutschMaster AI: map for Claude

## Start here if this is your first conversation about this app

- **The owner is not a programmer and will not remember the details below. You carry the process.** Write in Uzbek (Latin script), in short plain sentences without technical words. Give links to the exact page and the exact button names, a few steps at a time, and say what happens next.
- The owner usually says only what should change. Read this file and `docs/versiya_chiqarish.md`, make the change, test it, then lead the owner to the new version yourself. Do not ask how the app is built: it is all here.
- **Check early what is missing and ask for it once, with the place where it is:**

| What | How to see that it is missing | What to tell the owner |
|---|---|---|
| Write access to this repository | `git push` is refused (403) | Open https://github.com/apps/claude/installations/select_target, choose the account, **Only select repositories** → `deutschmaster` → **Save** |
| Secret `GOOGLE_MIJOZ` (only if GitHub has to build the release) | the GitHub build warns “GOOGLE_MIJOZ yo‘q” | The `client_secret….json` file from the owner's private Google Drive folder, or a new download: Google Cloud → Clients. Its text goes into the repository's Settings → Secrets and variables → Actions |
| Secrets `IMZO_FAYL`, `IMZO_PAROL` (only if GitHub has to build the release) | the build warns “IMZO_FAYL secreti yo‘q”, no APK | The signing key ZIP in the owner's private Google Drive folder. It holds `IMZO_FAYL.txt` and `IMZO_PAROL.txt`: their texts go to the same Secrets page under the same names. **Never make a new key** |

- The owner enters these values on GitHub personally. If a file with them is sent to you anyway, do not print it, do not commit it, and point to the Secrets page.
- **From a wish to a new version:** change → tests → look at the page (`tools/ekran.py`) → raise `APP_VERSION` and write `docs/yangiliklar.md` → push → test build in Actions → build EXE and APK, prepare the release as a pull request (`docs/versiya_chiqarish.md`, “Bitta tugma bilan”) → tell the owner in two sentences what is new and send the link: merging it is the owner's permission, never merge it yourself. The owner finds secrets and “Run workflow” tiring, so offer them only if you cannot build here → check that `releases/latest/download/yangilanish.json` shows the new version. Installed apps then offer it on their home page by themselves.
- Offer nothing that costs money, and do not suggest rewriting the app.
- After a big change update this file: the next conversation knows only what is written here.

## The app

Windows desktop app (Python 3.11+, CustomTkinter 6, SQLite). UI text is Uzbek (Latin, ‘ and ’). The owner reads Uzbek; answer in Uzbek.
This repository is all you need: no earlier chat or project folder is required. Releasing a version, the owner's one-time setup and what must never change: `docs/versiya_chiqarish.md` (read it before touching versions, file names or `config.UPDATE_PAGE`).
Read only the file a change needs. Every file is small, has one job and explains its own format in the docstring at the top.
`core/` is logic without any window, audio-device or image library (a test enforces it), so an Android front end can reuse it. `ui/` is the PC window.
The course is the backbone: `core/progress.py` knows the current lesson and its next step, and every section (words, tutor, listening, sentences, translation, exam, daily tasks) asks it.
What was learned comes back by itself: `core/repeat.py` holds the schedule, `core/plan.py` turns it into the plan of the day, and every result screen leads on with `App.next_action()`.

## How it fits together

```
main.py ── ui/app.py (App: window, menu, shared services) ── ui/registry.py ── ui/<page>.py
                 │                                                   │
                 ├── core/plan.py → what to do now                   ├── core/<feature>.py: rules, no window
                 ├── core/ai_engine.py → core/ai_client.py           ├── data_seed/: lessons, texts, exams (plain files)
                 ├── core/sync.py → core/google_drive.py             └── core/database.py: SQLite, the only place with SQL
                 └── ui/background.py: work in threads, answers in the window's thread
android/: a WebView front end over the same core/ and data_seed/ (Python runs in the phone through Chaquopy)
```

- **Start:** `main.py` allows one copy of the app (`core/single.py`), offers old results (`core/upgrade.py`), then opens `App`. `--eslatma` is the alarm window, `--saqlash` saves to the cloud after the window has closed.
- **Content becomes data:** files in `data_seed/` are read by the module named after them. Words are imported into the table `words` when a file changes; lessons, texts and exams are read from the files each time.
- **User data on disk:** `data/deutschmaster.db` (everything learned), `.env` (AI keys), `google.json` (sign-in), `data/xatolar.log` (errors), all under `config.HOME_DIR`.
- **Devices:** there is no server. Each device merges its database with one file in the hidden app folder of the user's own Google Drive.

## Decisions to keep, and why

- **Free only.** No paid API, server or hosting. Gemini and Groq work with the user's own free key, speech is edge-tts, everything else is offline.
- **For the owner's own use.** No app store, no accounts of our own. Keep it simple rather than general.
- **Small, targeted changes.** Fix the file that is wrong, do not rewrite working parts. No placeholder code: every function is complete.
- **One next step.** The app decides what to study; a page never leaves the user with a list of choices and no recommendation.
- **Every lesson has the same research-based order** (recall, see it in a text, rule, practice from easy to hard and mixed with old topics, own sentences, test). Each step has a small least result and the next step stays closed without it; building sentences is compulsory. A lesson finished once is never locked again, and no compulsory step needs AI or internet. The owner asked for this.
- **After the first wrong typed answer there is a hint, not the solution** (`exercises.hint`).
- **Photos are used only for the workbook**, not for emails and essays: a key exists there, so a misread letter is easy to notice. The owner agreed to this.
- **Checking is lenient on purpose.** Punctuation, capital letters and small typos are not mistakes; articles, verb forms and word order are. The owner asked for this.
- **The window never freezes.** Anything slower than a moment runs in `app.tasks`.
- **The tutor always helps and always speaks both languages.** Every German line has its Uzbek meaning beside it, there is one clear question, and a request for help is never refused. Temur and Zarina give a hint first and the full answer on the second request. The owner asked for this; `core/tutor.py` enforces it whatever the model answers.
- **Own words renew the exercises, they do not replace them.** Ready items stay; items made by the AI are checked by code and solved blind by a second request before anyone sees them, and they are prepared in the background (`own_words.Maker`), so an exercise never waits for the internet.
- **Repetition days** (1, 3, 7, 14, 30, 70 for words; 1, 2, 7 for topics) come from the owner.
- **The EXE is not code-signed** (a certificate costs money), so Windows warns once when it is downloaded by hand.

## Where to change what

| Change | File |
|---|---|
| Lesson: grammar, words, 5×4 tasks, listening, talk | `data_seed/course/<level>/NN_*.md` (format: `core/course.py`); `video: KUTILMOQDA_` means the lesson has no video yet, its first step shows the goals |
| Repetition: days, order, late lessons | `core/repeat.py`; days are the settings `repeat_words`, `repeat_topic`; one row per lesson in the table `repeats`; page `ui/repeat_view.py`. One word, mistakes bank: `core/srs.py`, `ui/flashcards.py` |
| Cloze text of a lesson | `data_seed/cloze/<level>.md` (format: `core/cloze.py`), page `ui/cloze_view.py` |
| Checkpoint exam after several lessons | `data_seed/checkpoint/<level>/<last lesson>.md` (format: `core/checkpoint.py`), page `ui/checkpoint_view.py` |
| Translation arena: a new text | `data_seed/translate/<level>.md` (format: `core/translation.py`), page `ui/translate_arena.py` |
| Video courses: order, lesson links, talk topics with words | `data_seed/video/` (formats: `core/videos.py`); page `ui/videos.py`, one topic `ui/unit_view.py`, the user's own links `ui/own_videos.py` |
| Which level is studied | `Database.level` (setting `level`), changed only through `App.set_level`; lower levels count as fully taught (`content.levels_up_to`) |
| Task kinds and answer checking | `core/items.py` `KINDS`, `core/exercises.py`; how they look: `ui/exercise_view.py` |
| How strict checking is (punctuation, typos, word order) | `core/answers.py`; the word forms it knows: `core/lexicon.py` |
| Sentence arena: ready sentences, which one comes next | `data_seed/sentences/<level>.md`, `core/sentences.py`; page `ui/sentence_arena.py` |
| Lesson steps: order, the least result each one needs, unlocking, stars | `core/progress.py` (`steps`, `closed`, `why_closed`, `is_open`), `core/exercises.py` (`PASS_SCORE`, `stars`); questions of the steps recall, mixed, sentences and the learner's own text: `core/flow.py`; page `ui/lesson_view.py`, own text `ui/own_text.py`, course map `ui/course.py`; the step list and stage shared with talk topics: `ui/steps_view.py` |
| “Matnda ko‘rish” before the rule: text, two meaning questions, one discovery question, own-life questions, sample | `data_seed/input/<level>.md` (format: `core/discovery.py`) |
| “Kamchiliklarim”: when a topic or skill counts as weak, the summary after every 10 lessons | `core/weakness.py`; page `ui/weakness_page.py` |
| Lesen and Hören: a new long text | `data_seed/{lesen,hoeren}/<level>/<last lesson needed>.md` (format, least length per level: `core/longtext.py`); page `ui/lesen.py`, Hören inside `ui/listening_arena.py`, both screens `ui/longtext_view.py`, the word board `ui/cloze_view.py` (`board=True`) |
| Workbook (PDF, colour and black-and-white): a new book, its answer key, checking | three files in `data_seed/books/` (format: `core/workbooks.py`), made by `tools/kitob/build.py` from `tools/kitob/*.src`; shelf tab, manual and photo checking `ui/workbook_view.py`, the PDF window `ui/pdf_view.py` |
| Reading a photographed page | `prompts/page_answers.md`, `AIEngine.read_page`, `AIClient.read_image`, route `vision` in `models.json`; picture files `ui/photo.py`. The AI only transcribes and never sees the key, the learner confirms what was read, `core/workbooks.py` marks it |
| Listening games | `GAMES` in `core/listening.py` (one function + one line); announcements and questions: `data_seed/listening/*.md`; page `ui/listening_arena.py` |
| Exam variant | next number in `data_seed/exam/<level>/` (line rules: top of `core/exam.py`); structure of each level, criteria, marking scale, sections without a break and pass rule: `FORMATS` in `core/exam_formats.py` (checked against the Goethe-Institut's Durchführungsbestimmungen); page `ui/exam.py`, task views `ui/exam_parts.py` |
| “Qanday yoziladi” lessons of Email and Esse: rules, template, phrases, sample, questions | `data_seed/writing/<level>/<email or essay>_<number>.md` (format, results and matching a task with its template: `core/writing_guide.py`); list and lesson `ui/writing_guide_view.py`, the page with its two tabs and the editor `ui/writing_base.py` |
| Library: a ready book, chapter questions | next number in `data_seed/library/<level>/` (format: top of `core/library.py`), free web sources: `data_seed/library/manbalar.tsv`; page `ui/library.py`, reading window `ui/reader.py` |
| Meaning of a tapped word (offline) | `core/glossary.py`: words of the book, `data_seed/library/{kichik_sozlar,qoshimcha_lugat}.md`, course words; column `ui/word_panel.py`; AI answers: `prompts/{word,translate}.md` |
| The user's own books | EPUB, FB2, TXT, HTML: `core/ebooks.py`; shelf and place: `core/shelf.py`; PDF: `ui/pdf_file.py` (text and picture), `ui/pdf_view.py` |
| Words outside the course | `data_seed/vocab_<level>.tsv`: `level\|topic\|pos\|article\|lemma\|plural or forms\|uz\|example_de\|example_uz`; pos: n v a d x; no plural: `—` |
| Ready links under “Mening videolarim”, ready email/essay/dialog tasks | `data_seed/videos.tsv` (`level\|topic\|url\|title`), `data_seed/{email,essay,listening}.json` |
| Level buttons A1–B2 that stay visible | `LevelTabs` in `ui/widgets.py` |
| Levels, topics, word counts, exam time | `core/content.py` (`ACTIVE_LEVELS` opens a level) |
| Plan of the day (home, sidebar, alarm, “Keyingisi” buttons) | `core/plan.py`: `today`, `now`; a new daily practice is one function in `PRACTICE`; page `ui/home.py` |
| AI model, provider order, waiting time | `models.json`: `routes` names a pool (`fast`, `smart`, `stt`) that each provider lists; after `patience` seconds the next model starts beside the slow one, `limit` is the total |
| How the AI behaves or grades | `prompts/*.md` (`$name` placeholders are filled by `core/ai_engine.py`) |
| Fields of an AI answer | `core/schemas.py`, then the matching `_clean_*` in `core/ai_engine.py` and the page |
| The user's own words of a lesson, talk topic or grammar video (“Mening so‘zlarim”): finding, adding, exercises, test, repetition, tutor | `core/own_words.py` (`Spot` is the place; tables `own_words`, `own_items`); the word card and the two lists: `ui/own_words_view.py`; AI: `prompts/own_word.md`, `own_items.md`, `own_items_solve.md` |
| Tutor: name, voice, timbre, alarm line, `help` (`full` or `step`: first a hint) | `tutors.json` + `prompts/persona_<id>.md`, six different characters + `assets/avatars/<id>/{idle,talking,thinking}.png` |
| What the tutor says in one turn (two languages, one question, help) | `prompts/tutor.md` and its parts `tutor_*.md`, `schemas.TUTOR`; what the code guarantees: `core/tutor.py`; the bubble: `ui/speaking.py` `_reply_bubble` |
| Words the tutor asks, what counts as said | `own_words.talk_words`, `Database.practice_words`, `prompts/tutor_vocab.md`, `_spoken_words` in `core/ai_engine.py`, `ui/speaking.py` |
| Speech recognition; microphone and player | `core/ai_engine.py` `transcribe`, `prompts/transcribe*.md`; `ui/audio.py` |
| Alarm | `core/reminders.py` (Windows Task Scheduler), `ui/alarm_window.py`, `ui/reminder.py` (settings) |
| Google sign-in | `core/google_drive.py` (`connect`), texts of the steps in `ui/cloud.py` (`GUIDE`). With the app's own client `google_client.json` in the app root (`config.GOOGLE_CLIENT_PATH`) it is one step (`one_step`); without it the user fetches a personal client file (steps file, sign_in, drive) |
| Opened lessons with their videos, YouTube playlist links | `core/videos.py` (`opened`, `opened_units`, `playlists`, `OFFLINE_NOTE`); page `ui/opened_videos.py`. Never add video downloading: YouTube's terms forbid it |
| Vocabulary as PDF | what goes in: `core/handout.py`; the PDF writer (no library, embedded Inter): `core/pdf.py`, `core/fonts.py`, `assets/fonts/`; page `ui/handout_view.py` |
| What is saved to the cloud and how two copies merge | `TABLES` in `core/merge.py`; when it runs: `core/sync.py`, `main.py --saqlash` |
| AI keys that travel between the user's devices through their own Drive | `core/cloud_keys.py`: pages save a key only with `cloud_keys.save`; the switch is the setting `cloud_keys`. Never log a key |
| Moving to a new version: old files, results left in another folder | `core/upgrade.py`; the question is asked in `main.py`, by hand in `ui/settings.py` |
| New version notice, download, checks | `core/updates.py` (shared with Android, no UI); Windows card and install: `ui/updater.py`, update mode `/YANGILASH` in `tools/ornatgich.nsi` |
| Release: version number, news lines, list of files, GitHub build | `core/config.py` `APP_VERSION`, `docs/yangiliklar.md` (a test wants an entry), `tools/nashr.py`, `tools/chiqarish.sh`, `.github/workflows/ruxsat.yml` (publishes prepared files after the owner's merge), `nashr.yml` (builds with secrets) |
| Android app | `android/` (its own map: `android/CLAUDE.md`); it uses `core/` and the resource folders of this root |
| Installed EXE | `tools/EXE_YASASH.bat` runs `tools/ilova.spec` (PyInstaller, one folder) and `tools/ornatgich.nsi` (NSIS, per user). A new resource file or folder goes into `ilova.spec` |
| Tables | append a script to `MIGRATIONS` in `core/database.py`, never edit an old one; add new history tables to `core/merge.py` |
| New page | class based on `ui.widgets.Page` in `ui/`, plus one line in `ui/registry.py`; several screens inside one page: `StackPage` and `View` |
| Colours, fonts, shared widgets | `ui/theme.py`, `ui/widgets.py` |
| Public home, privacy and terms pages that Google's consent screen links to | `docs/*.html`, `docs/style.css` (static, Uzbek and English; GitHub Pages serves the folder `docs/`). Update the privacy page when the app stores or sends something new |
| Next stages | `docs/keyingi_bosqich.md` |

## Rules

- Network, audio and file work goes through `self.app.tasks.run(work, on_done, on_error)`; only the main thread touches widgets.
- SQL lives only in `core/database.py` and `core/merge.py`; HTTP to Groq and Gemini only in `core/ai_client.py`, to Google Drive only in `core/google_drive.py`, to the releases page only in `core/updates.py`.
- Raise `AIError`, `AudioError` or `GoogleError` (`ValueError` for input) with an Uzbek message; the page shows it as is.
- Everything must still work without a key and without internet, except what needs them; then say so in one sentence.
- Widget classes must not define names that tkinter or customtkinter use (`_draw`, `_register`, `_options`, `_name`); tests check it. `ui/tkfix.py` works around a tkinter bug, keep it.
- A noun always has an article and a plural. The database enforces it.
- Never ask for something the course has not taught: `lexicon.unknown(sentence, level, lesson)` names untaught words, tests check every ready sentence and every written answer.
- Seed files are re-imported when they change: learned progress and the user's own words stay, words the user deleted stay deleted, unlearned words removed from the files disappear.
- The window must fit 980×600: long text uses `WrapLabel`.
- A file named like `models.json` or `tutors.json` in the `DEUTSCHMASTER_HOME` folder overrides the bundled one (used for tests).
- The user's files are in `config.HOME_DIR`: the app folder in the ZIP copy, `%LOCALAPPDATA%\DeutschMaster AI` in the installed EXE (`config.FROZEN`). Never write into the program folder.
- This repository is public: no personal data, keys, or private addresses in any file, commit message or test.
- Do not ship `data/`, `.env`, `.venv/`, `dist/`, `build/`, `google.json` or a `client_secret*.json`. `google_client.json` (the app's own desktop client) is shipped inside the EXE and APK but stays out of the repository: GitHub blocks it as a Google secret. Builds read it from the root, GitHub Actions from the secret `GOOGLE_MIJOZ`. The Android signing key (`imzo/`) and its password never enter any repository, chat or log: the owner keeps them and GitHub Secrets holds a copy.
- Publishing a release reaches every user. Do it only when the owner asks for it in this conversation.

## Check

`python -m pip install pytest pypdf`, then `python -m pytest -q tests` (about 10 seconds, no network, no keys). The tests read every lesson, game and exam file, so run them after editing content too.

See the window: `python tools/ekran.py home settings` saves pictures of pages to `dist/ekran/` (`--size 980x600` for the smallest window; on Linux without a screen put `xvfb-run -a -s "-screen 0 1536x864x24"` in front). Look at them after every change in `ui/`.

Build and release: `docs/versiya_chiqarish.md`. GitHub builds the EXE on real Windows and the APK on Ubuntu, so no Windows computer is needed.
