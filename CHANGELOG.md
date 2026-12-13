# CHANGELOG



## v0.2.0 (2026-12-13)

### Documentation

* docs: document 50-title classification batches ([`71220b9`](https://github.com/DawidDykas/Agent_news/commit/71220b9d91b03c6a4b2c458971960b595cd7999d))

### Feature

* feat(fetch): skip duplicate article titles within seven days

Incoming titles are normalized and compared with recent articles using a blended sequence/token similarity probability. Matches at or above 0.85 are skipped and logged with their probability; differing numeric tokens are capped below the threshold so date-stamped posts stay separate. ([`91e887c`](https://github.com/DawidDykas/Agent_news/commit/91e887c9b571a9cd76f36295245684eb613f6548))

* feat(articles): add preference tabs for in/out of preference articles

The Articles page gains All / In preferences / Outside preferences tabs backed by an exists subquery over user_preferences. The active tab survives search, category, date and pagination via a hidden preference field. ([`eeb2b9f`](https://github.com/DawidDykas/Agent_news/commit/eeb2b9fd4504f18349a25933734d10fea85cce61))

* feat(ai): classify titles in 50-title batches and summarize only relevant categories

Title classification now sends 50 titles per model call instead of one call per article, and fetch no longer queues per-article processing. Only articles whose categories intersect user preferences are summarized; excluded articles are classified, counted separately and labelled in the Articles table. ([`ee95e15`](https://github.com/DawidDykas/Agent_news/commit/ee95e1566f49d56fba2861e11baec2ae1d6694bd))

* feat(ai): summarize every article regardless of feed preferences

The automatic pipeline queued only articles in preferred categories, leaving 30 of 121 articles without summaries. process_article and process_unprocessed now handle every classified article; preferences continue to drive the feed and personalized report. queue-status again counts all unsummarized articles. ([`908d9ad`](https://github.com/DawidDykas/Agent_news/commit/908d9ad003d1afdb1ee99c1fb6d5b3e788c7b2f7))

* feat(settings): restructure the SMTP and report schedule cards

Split the combined card into SMTP server, report schedule and automatic summaries sections with visible labels, a grouped send-times panel showing slots side by side, and a shared save bar. ([`a8cd37b`](https://github.com/DawidDykas/Agent_news/commit/a8cd37b19a5628d947f143b1f45a8523c579a0d7))

* feat(reports): polish the Gradient Glass report layout

Make the gradient cover the full A4 page through a fixed print background, inset the content from the edges, and give the glass cards more contrast. Add an In this report index with per-category story counts so the overview page no longer ends in a large empty band. ([`64591e1`](https://github.com/DawidDykas/Agent_news/commit/64591e1bb62d4dbf2cac8e2a5251ffe7691dc407))

* feat(settings): edit multiple daily report times

The settings page now lists every schedule as an HH:MM row with add/remove controls instead of a single interval field. Saving reconciles rows by local time, stores next_send_at in the REPORT__TIMEZONE zone (Europe/Warsaw by default), and daily advancement keeps the requested local hour across DST changes. ([`56639bf`](https://github.com/DawidDykas/Agent_news/commit/56639bff0f6619de6386440264c15521d91ba4ee))

* feat(settings): collapse the report template picker by default

Wrap the template gallery in a native details element so the section stays collapsed until opened, showing the selected template name in the summary. Opening or resizing re-fits the preview iframe, and changing the radio updates the summary label. ([`fe86926`](https://github.com/DawidDykas/Agent_news/commit/fe869263ab77adde2cab5b5662235380a8b6462d))

* feat(reports): add 20 selectable report templates with live preview

Move report rendering to HTML/CSS and WeasyPrint so the settings preview and the e-mail PDFs share one source. Settings gains a template gallery with a scaled preview iframe, persisted as app_settings.report.template and applied to both attachments. The Docker runtime and CI install the pango/font packages, Carlito moves to /static/fonts, and the 20 layouts include print overrides for grid, float and vertical-text variants. ([`af5e93b`](https://github.com/DawidDykas/Agent_news/commit/af5e93bde83d3dbe647781564c1f601b385013e2))

* feat(reports): attach general and personalized PDF reports

send_report_email now attaches two PDFs: the alphabetical general report and a personalized variant that sorts sections by category preference weight and shows each weight. The layout uses a coloured header card, rounded section cards with accent bars and justified body text. Aggregate summary generation now blends every stored preference instead of the dead anonymous-only lookup. ([`7bb8df0`](https://github.com/DawidDykas/Agent_news/commit/7bb8df0b20d118cf70dbb26a8c891306adc5148d))

* feat(reports): attach a styled PDF to report e-mails

Render the period summaries with ReportLab into an A4 PDF (title, meta line, category sections, key points, page footers) and attach it in send_report_email. Carlito is bundled for Polish diacritics; Chinese reports use ReportLab&#39;s built-in CID font. The message builder is split out and covered by tests/unit/test_report_pdf.py. ([`6a86fb8`](https://github.com/DawidDykas/Agent_news/commit/6a86fb87c57b2efe81f41dfe7258986b03c44d9d))

### Fix

* fix(reports): regenerate report summaries when the language changes

CategorySummary now records the language used to generate it. Summary caching includes that language, and send_report_email regenerates stale report rows with the current global ai.summary_language before rendering the PDF, so dynamic sections match the static labels. ([`36cdf89`](https://github.com/DawidDykas/Agent_news/commit/36cdf8975de955c753f84c0569f2150009af04da))

* fix(articles): stop passing the queue event as a pagination offset

The queue:changed listener handed its CustomEvent to refreshArticlesTable, producing /articles/partial?offset=[object CustomEvent] and repeated 422 responses. The listener now calls the function without arguments and the offset is validated as an integer. ([`bbe9b33`](https://github.com/DawidDykas/Agent_news/commit/bbe9b334d4a97fae3b3dc28220218921e1c58b24))

* fix(ai): count only preference-eligible articles in the queue status

The Articles counter reported every article without a summary (41), including categories the automatic pipeline deliberately skips. Count only articles in categories present in user preferences, falling back to all articles when no preferences exist. ([`cc6e790`](https://github.com/DawidDykas/Agent_news/commit/cc6e790dbf8d972224f6f746e1686b7cec191b80))

* fix(settings): keep stored SMTP and summary values on partial saves

Fields omitted by a partial form no longer blank email.host, email.port, email.username, email.sender, email.use_tls or the summary schedule. The UI sends explicit true/false values for the three checkboxes, and a regression test covers a form that submits only scraper fields. ([`34690cd`](https://github.com/DawidDykas/Agent_news/commit/34690cd1fe2560b2f74bb1e4e315d0e2ba0c2a6d))

* fix(reports): count unique stories in the report header

The header summed article_ids from the overview and every category, double counting the digest (302 instead of 82). Count the unique union, and for the personalized report ignore the global overview so the number reflects only the preferred categories. ([`5d2e7ef`](https://github.com/DawidDykas/Agent_news/commit/5d2e7ef2eb7c7264aba70db91131b4b1d2148865))

* fix(settings): prefer the configured report recipient over the schedule

The settings field read report_schedules.recipient first, so an old schedule address overwrote app_settings.email.recipient on save. Render the configured address first and add a fixture that snapshots and restores the single report schedule row in the settings tests. ([`bbff5ff`](https://github.com/DawidDykas/Agent_news/commit/bbff5ffc902e913f9aa67641a0eeaab5a5bf6eb9))

* fix(reports): limit the personalized PDF to preferred categories

The personalized attachment listed every category because _ordered_rows only re-sorted them. When any preference weight is positive, keep just those categories; fall back to the full list when no preferences exist. The general report is unchanged. ([`298f749`](https://github.com/DawidDykas/Agent_news/commit/298f7498d1766f6bb74e5ca27a0dff7e92a6c430))

* fix(settings): persist the SMTP STARTTLS checkbox

The settings form never sent email_use_tls, so every save forced app_settings.email.use_tls to &#34;false&#34; and broke STARTTLS providers such as Gmail. Add the checkbox, submit it only when checked, and fall back to the configured value when the row is absent. The new integration test covers both directions and restores email.* rows. ([`5fe55bf`](https://github.com/DawidDykas/Agent_news/commit/5fe55bfa054aad8376e76aa26684ee745216df0c))


## v0.1.1 (2026-12-12)

### Chore

* chore: ignore the local .opencode workspace

The two files it holds (viz-skin.json, ocv-debug.log) are machine-local, so a
git add -A would otherwise publish the debug log. git check-ignore now matches
both paths and git status no longer lists them. ([`e243f9e`](https://github.com/DawidDykas/Agent_news/commit/e243f9e0b031de5daa40283dd5203cd0b578106c))

### Documentation

* docs: describe the loopback ports and the session-key refusal

README no longer claims the placeholder key only logs a warning, and the
settings table now points at POSTGRES_BIND_HOST / REDIS_BIND_HOST /
MAILPIT_BIND_HOST. docs/backend.rst gains the same rule for the API docs. ([`651983d`](https://github.com/DawidDykas/Agent_news/commit/651983dc406d2d6ac895b4a8b8c750cf78c92a18))

### Fix

* fix(compose): publish database, redis and mailpit on loopback only

docker-compose published 5432 (PostgreSQL, agent_news/agent_news), 6379 (Redis,
no password) and 1025/8025 (Mailpit) on every interface, so a host with a
public IP exposed the database and the broker.

The four entries now take POSTGRES_BIND_HOST / REDIS_BIND_HOST /
MAILPIT_BIND_HOST defaulting to 127.0.0.1 (the API keeps API_BIND_HOST=0.0.0.0
because it authenticates). Measured after recreating the containers with
ss -ltn: 127.0.0.1:5432, 127.0.0.1:6379, 127.0.0.1:1025, 127.0.0.1:8025, no
0.0.0.0 rows; row counts unchanged (97 articles / 84 summaries / 2 sources /
10 categories / 1 preference / 16 settings) and /health/ready still 200. ([`9804e2c`](https://github.com/DawidDykas/Agent_news/commit/9804e2ce1f0e7dabe722ea47109389743bf20412))

* fix(security): refuse to start on a placeholder session key

docker-compose falls back to SECURITY__SECRET_KEY=change-me-in-production, and
that string was not the value SecuritySettings considered default, so the
startup check only warned for one of the three shipped placeholders.

PLACEHOLDER_SECRET_KEYS now covers all three (dev default, compose fallback,
.env.example value) and ensure_usable_secret_key raises
InsecureSessionKeyError when the key is a placeholder and DEBUG is off; debug
mode still boots with a warning. Proved both ways: with change-me-in-production
and DEBUG=false the app aborts in the lifespan with the generate-one hint,
while the real 64-char key from .env logs in and answers /health/live 200.
8 new tests. ([`ab809c5`](https://github.com/DawidDykas/Agent_news/commit/ab809c552961dec627eb8df7604038f4c873035a))


## v0.1.0 (2026-12-12)

### Build

* build(compose): forward the SECURITY__ settings to the containers

The env anchor enumerates every variable it passes, so SECURITY__SECRET_KEY
from .env never reached the API and it kept warning about the development
key. Forward the signing key (falling back to SECRET_KEY), the TTL and the
secure-cookie flag. ([`0fb2fcf`](https://github.com/DawidDykas/Agent_news/commit/0fb2fcf59a0f7d78013bb2e57d1c429e774ca716))

* build(security): add the auth dependencies and the SECURITY__ settings group

argon2-cffi for password hashing and itsdangerous for the signed session
cookie. SecuritySettings carries its own prefix, so an ambient SECRET_KEY
or COOKIE_NAME in the developer shell cannot become the signing key; the
shipped default is detectable via uses_default_secret and the lifespan logs
a warning when it is still in place. ([`44fc5a8`](https://github.com/DawidDykas/Agent_news/commit/44fc5a8e0cdf518ef07ef6debf3e85cb3c3388c9))

* build(celery): autoscale the main worker instead of fixed concurrency

The default worker ran with --concurrency=4 while the AI queue is bursty
(each fetch queues one task per new article). Run with
--autoscale=CELERY_AUTOSCALE_MAX,CELERY_AUTOSCALE_MIN and
CELERY__WORKER_PREFETCH_MULTIPLIER=1 so idle backlog shrinks back and each
process reserves one task. Tuning needs only .env plus &#39;docker compose up
-d worker&#39;. ([`289836a`](https://github.com/DawidDykas/Agent_news/commit/289836a038b7af09be22085cea055e0fc75aa91b))

* build: move the application port to 9191

Update the container command, healthcheck, Compose mapping, environment defaults and documentation so the UI and API listen on 9191. ([`c33bd73`](https://github.com/DawidDykas/Agent_news/commit/c33bd7363f86f92fdc41bdf099cd9fac54fda2bb))

* build: align local Python version with Docker and CI ([`a89789e`](https://github.com/DawidDykas/Agent_news/commit/a89789e8dd394473c598224b4cfb4311dad38ca4))

* build(ui): self-host frontend assets

Replace the Tailwind CDN, unpkg scripts and Google Fonts with a compiled Tailwind stylesheet, vendored HTMX/Alpine and a system font stack served through StaticFiles. ([`5e47d73`](https://github.com/DawidDykas/Agent_news/commit/5e47d73c5fa65c74c11c0d89febc666271ea02a2))

* build(package): declare Apache-2.0 license metadata ([`ff8d98f`](https://github.com/DawidDykas/Agent_news/commit/ff8d98f554a81ac0554173ad007ee5a95606d2fc))

* build(docker): add application image and compose stack ([`3ebaa26`](https://github.com/DawidDykas/Agent_news/commit/3ebaa2654d4fb6e5be853fb5010e825dac4891ef))

* build(deps): add langchain text splitters ([`eaef318`](https://github.com/DawidDykas/Agent_news/commit/eaef318a291fe1a9a8d0605c638ac68dddbc88e2))

### Chore

* chore(db): annotate the variadic repository arguments

BaseRepository passed **kwargs, **filters and Any around untyped; give the
generic helpers object-typed variadics and ColumnElement ordering so
ANN003/ANN401 report nothing for the module (get() now takes identifier
instead of shadowing the builtin). Same for LLMProviderFactory.create&#39;s
**kwargs. ([`7e08aaa`](https://github.com/DawidDykas/Agent_news/commit/7e08aaa983d2970ff0670125e16b602f1b20abfe))

* chore(ui): annotate the UI route and helper return types

Every handler in app/api/ui_routes.py now declares what it returns
(HTMLResponse, JSONResponse, Response for the two handlers that pick per
request, tuple/list for the query helpers), so ruff ANN201 reports nothing
for the module. FastAPI rejects a union of two Response classes as a
response model, hence Response for the mixed handlers. ([`198afd0`](https://github.com/DawidDykas/Agent_news/commit/198afd0f77c2457f0fde78a29263fb8046a51ed9))

* chore(api): import PageParams at module level

get_pagination_params annotated its return with the string &#34;PageParams&#34;
and imported the class inside the body, so ruff reported F821 on the
annotation. Import it at the top (it is used at runtime anyway) and drop
an unused pytest import from the worker AI tests. ([`4b9c3cd`](https://github.com/DawidDykas/Agent_news/commit/4b9c3cd69279ce2357b16a6eeb3d58bc3940ddfa))

* chore(ui): drop the unused category modal template

partials/category_modals.html had no references; the live modal is
partials/modals.html. ([`0ce2d12`](https://github.com/DawidDykas/Agent_news/commit/0ce2d12c2c6997cf31aebf62857fa28d2afebfee))

* chore: clear the semantic ruff findings in app/

- drop the unused PageParams imports (F401) and the redundant &#39;pass&#39;
  bodies left after class/task docstrings (PIE790)
- summarizer: the enumerate index was unused (B007) and a fallback path
  logged at error level, which implied a failure (TRY400)
- logging.exception already carries the exception, so drop the duplicated
  &#39;: {e}&#39; from four handlers (TRY401)

Style-only rules (COM812, Q000, UP045, I001) are untouched. ([`1b9d4fb`](https://github.com/DawidDykas/Agent_news/commit/1b9d4fbe0a0001d6be2140b35d2d59a59fd0a711))

* chore: drop leftover docs/test scaffolding

scrips/autodocs.sh (misspelled directory) deletes app/docs/build/html,
a path that does not exist, and duplicates the documented root make.bat.
tests/run_test_scrips.py, tests/pytests/ and tests/scrips_tests/ hold
&#39;example_tests .py&#39; files (space in the name) that pytest never collects
because python_files is test_*.py. ([`1449788`](https://github.com/DawidDykas/Agent_news/commit/144978868c5847198869d8988fad3c4c1505c3f3))

* chore: remove the dead root entry point and unused crawl4ai helper

main.py only defined a main() that passed, while the container runs
uvicorn app.main:app, so it was compiled by CI for nothing. The same CI
step also compiled app/utils/scrapping.py, a 21-line crawl4ai star-import
helper that nothing references (and whose import pulls .env into the
process). Drop both and keep compileall on app plus scripts. ([`fcaa913`](https://github.com/DawidDykas/Agent_news/commit/fcaa913383eb92ac1423e5bab8081e2efafe3d09))

* chore: ignore local database backups ([`cfeb7d5`](https://github.com/DawidDykas/Agent_news/commit/cfeb7d5bac8fc4fd251428595a8d1c7154dd95a5))

* chore: translate developer-facing Polish descriptions to English

Replace Polish Pydantic field descriptions and env file comments with English equivalents. User-facing UI text, i18n dictionaries and AI prompts are intentionally left in Polish. ([`e76f8e5`](https://github.com/DawidDykas/Agent_news/commit/e76f8e575c39c0eafb4549af9c0e3eda2b138a69))

* chore: ignore local env files and stop tracking .env ([`6af3ffd`](https://github.com/DawidDykas/Agent_news/commit/6af3ffd7256838815cd4b80da323a9fe1cc89d8e))

* chore: update project config and dependencies for Phase 1

- Rename project to agent-news v0.3.0
- Add FastAPI, SQLAlchemy, Celery, LangChain, structlog dependencies
- Fix package structure (app/ instead of app/src/)
- Update build config for hatch
- Update docs conf.py for new package structure ([`06b70de`](https://github.com/DawidDykas/Agent_news/commit/06b70de76a6bf074d59845d1f5b4e14475c239b2))

### Ci

* ci(ui): add frontend build, lint and test checks

Run Python lint and tests with PostgreSQL, verify the compiled stylesheet and module syntax, build the docs strictly, and replace the broken auto-commit workflow with a release job. ([`b7c947c`](https://github.com/DawidDykas/Agent_news/commit/b7c947c553fd16b524eee43f2d05a87598095bc9))

### Documentation

* docs(readme): re-capture the articles panel after the source column change ([`cba1851`](https://github.com/DawidDykas/Agent_news/commit/cba18515ab90d54803e442aec00b9c55beaa58b0))

* docs(readme): refresh the panel screenshots and add alerts

All ten panels were re-captured at 1440x900 from the running stack in the
signed-in UI: dashboard, feed, articles, article detail, sources, categories,
summaries, preferences, alerts, settings. The gallery was regrouped (article
detail moved up, alerts added, settings no longer labelled &#39;AI settings&#39;) and
notes that a session is required. Total 1.4 MB of PNGs. ([`cf92017`](https://github.com/DawidDykas/Agent_news/commit/cf920176947519d4160b4dc2233fb5068c0a7f7a))

* docs: explain the login flow and the session settings

README documents create-admin (exit codes, --password-stdin), lists the
SECURITY__ variables, explains the 303/401/HX-Redirect behaviour and how
rotating the signing key invalidates every session. .env.example carries
the new keys. ([`3b3b4f2`](https://github.com/DawidDykas/Agent_news/commit/3b3b4f246acb91a549932954c27d4d10f39994c1))

* docs: complete the reST contracts for the new helpers

provider_is_configured documents the ValueError it raises for an unknown
provider, save_provider_settings lists the missing-credential rejection,
and paginate_statement takes a typed Select instead of Any. Also clarify
the seed log line: the service returns the defaults it ensured, not the
number of categories in the database. ([`4dd2a49`](https://github.com/DawidDykas/Agent_news/commit/4dd2a499fc4aae66d6a58e2af049879915d86e10))

* docs(db): keep the alert repository fields together

A plain paragraph between :param entries broke the docutils field list,
which docs/autoapi turned into a Sphinx warning under -W. ([`caf03d3`](https://github.com/DawidDykas/Agent_news/commit/caf03d382f2df85bae366cfd688eb0bca0389f70))

* docs(backend): document architecture and fill docstring gaps

Add a backend architecture page covering runtime, database, pipeline, configuration, jobs and known gaps. Document migration steps and clarify unused helpers and the async DSN. ([`4c3fe7e`](https://github.com/DawidDykas/Agent_news/commit/4c3fe7e28ae7e30a89154e9335f98a2a7b1ed495))

* docs: rebuild Sphinx documentation with AutoAPI

Point AutoAPI at app/, add project metadata and a Windows make.bat, and regenerate the HTML and doctree output. ([`18ca914`](https://github.com/DawidDykas/Agent_news/commit/18ca9140c1b004efe9666b88d5f96e01f77ea199))

* docs: add English reST docstrings across the codebase

Document every module, class, function and method in app/, scripts, main.py and alembic/env.py with Sphinx-style reST fields (:param:, :returns:, :rtype:, :raises:). No executable code changes. ([`a2008bd`](https://github.com/DawidDykas/Agent_news/commit/a2008bd63cd0bbf206e049639502cc15bbe285ad))

* docs(readme): add UI screenshot gallery ([`a93188b`](https://github.com/DawidDykas/Agent_news/commit/a93188b9cdf442f5669dff93ccd385b7c63a8511))

* docs(screenshots): add UI captures for all main pages ([`620b86d`](https://github.com/DawidDykas/Agent_news/commit/620b86d8a01f151e954fe82efbf93e5a5316da17))

* docs(readme): add badges and Mermaid architecture diagrams ([`4752cb5`](https://github.com/DawidDykas/Agent_news/commit/4752cb5fdad9f33beabffb157bc4aeebf672c033))

* docs(env): document AI, SMTP, and runtime configuration ([`fa16d7b`](https://github.com/DawidDykas/Agent_news/commit/fa16d7bfc2f7d1b81b83ff51f43f19665c0f89fe))

* docs: add comprehensive project README ([`44410ee`](https://github.com/DawidDykas/Agent_news/commit/44410eeefe36c85dce76b01731039946ed5cc04f))

### Feature

* feat(ui): let the operator change the password from settings

A card on /settings posts the current and the new password; the route
verifies the current hash, requires both fields to match, applies the
12-character policy and reports the outcome through /settings?pwd=...
(changed / wrong / mismatch / weak) so no secret is echoed back. CSRF comes
from the existing middleware and the messages are translated to en/pl/zh. ([`dcc174e`](https://github.com/DawidDykas/Agent_news/commit/dcc174ee551b0799ed630ff50b803794f4238de2))

* feat(cli): add set-password

The stack ships with no way to rotate the operator password, so a mistyped
create-admin password was permanent. set-password re-hashes an existing
account (case-insensitive lookup), enforces the same 12-character policy and
shares the 0/1/2 exit codes with create-admin. ([`250b76c`](https://github.com/DawidDykas/Agent_news/commit/250b76c7a42035fa957325f7d76371a57357c506))

* feat(auth): make the session the only source of identity

get_current_user_id now returns the signed-in account and keeps the
X-User-ID header only as an unreachable fallback, so a header cannot
impersonate another account. The first create-admin call also adopts the
pre-auth &#39;anonymous&#39; preference rows, which is how the existing personal
feed survives the switch (verified: the row&#39;s user_id becomes the admin&#39;s
uuid). ([`c20fa4d`](https://github.com/DawidDykas/Agent_news/commit/c20fa4dca9f7413bfd216717a64eda15efdc0e8c))

* feat(auth): require a signed-in session for pages and the API

/login renders a form carrying the CSRF token; POST /login verifies the
Argon2id hash, throttles five failures per username+IP for five minutes
(429 with Retry-After), logs rejections without the password, and redirects
only to local paths. On success it sets an HttpOnly, SameSite=Lax session
cookie and records last_login_at; /logout expires it.

AuthMiddleware attaches request.state.user and refuses anonymous requests:
303 to /login?next= for pages, 401 JSON for /api, HX-Redirect for HTMX
partials. The user menu now shows the operator name and a working logout
form instead of the dead Profile/Log out links.

The CSRF middleware also reads the token from a urlencoded form body, so the
no-JavaScript login form is still protected; Starlette replays the body to
the route (verified by the login tests). ([`4aace79`](https://github.com/DawidDykas/Agent_news/commit/4aace794465de92df923c2003ae253906ea9206f))

* feat(cli): create the operator account from the compose stack

python -m app.cli create-admin --username admin prompts twice (or reads one
line with --password-stdin), enforces the 12-character policy before any
write, refuses a case-insensitive duplicate and returns 0/1/2 so scripts can
tell success from &#39;exists&#39; and &#39;weak password&#39;. ([`f49cd71`](https://github.com/DawidDykas/Agent_news/commit/f49cd71201db1f80733035d7bc4f8a83b15339ae))

* feat(auth): sign the session into an httponly cookie

SessionCodec serialises {&#39;uid&#39;: &lt;uuid&gt;} with itsdangerous, rejects missing,
tampered, foreign-key and expired tokens as &#39;not signed in&#39;, and sets the
cookie with HttpOnly, SameSite=Lax, Path=/ and a configurable TTL (Secure
from SECURITY__COOKIE_SECURE). ([`05bd2cf`](https://github.com/DawidDykas/Agent_news/commit/05bd2cf6cef297fc05dbbc47aa2ce05d9a4c6305))

* feat(auth): hash passwords with Argon2id

hash_password/verify_password wrap argon2-cffi; a malformed stored hash
counts as a failed login instead of an exception, needs_rehash drives the
silent upgrade after a successful login, and burn_verification_time spends
the same work for an unknown username so the response time cannot reveal
whether an account exists (measured 73.5 ms vs 70.6 ms, ratio 0.96). ([`7d391c0`](https://github.com/DawidDykas/Agent_news/commit/7d391c00ed1e97060393b883593213d8bfcfa966))

* feat(db): add the users table and its repository

users(id, username, password_hash, is_active, is_admin, last_login_at,
created_at, updated_at) with a unique index on lower(username) so the login
form cannot create Admin/admin twins. The repository exposes case-insensitive
lookup, an account count for the CLI and last_login tracking.

Verified the migration both ways on agent_news_bench: upgrade creates pk_users
plus uq_users_username_lower, downgrade removes the table, upgrade re-creates
it. Applied to the dev database. ([`5aeff1b`](https://github.com/DawidDykas/Agent_news/commit/5aeff1b91a7203336a1e82d85f0a839234b9b834))

* feat(logging): trace the alerts listing and the summary polling

Both handlers were silent: log the effective alert filters plus the total,
and whether a polled article already has a summary. Both at debug level so
the 2s polling loop cannot flood production logs. ([`fe9785c`](https://github.com/DawidDykas/Agent_news/commit/fe9785cc60f10de97595d30d776bfa15554502aa))

* feat(logging): wire module loggers into the new code paths

ui_routes had no logger at all: log the seed result, the queued article,
saved settings (provider/model/language only, never secrets), the rejected
provider, a failed settings verification and the manual feed refresh (which
also removes the unused-argument finding). scraper_settings warns when the
stored interval is not an integer, and the alert repository logs when it
reuses an open alert. No dependencies the workers already lacked. ([`b2d768c`](https://github.com/DawidDykas/Agent_news/commit/b2d768c3e43892fdd92ae25ab2d830b66987153c))

* feat(settings): store and apply the scraper defaults

The &#39;General settings&#39; card saved nothing: its inputs had no name, the
form JS never sent them, the handler ignored them and nothing read them.

Persist scraper.default_fetch_interval_minutes and scraper.user_agent in
app_settings, render the stored values, feed the interval into the new
source modal, and pass the user agent to both scraper call sites. The
handler also keeps the stored AI provider/model when the form omits them
instead of silently resetting to openai/gpt-4o. ([`2090eea`](https://github.com/DawidDykas/Agent_news/commit/2090eea09bf9d4b92456f64e479cded08c721343))

* feat(alerts): paginate the alerts table

_load_alerts capped the list at 100 rows with no pager, so with 127
unresolved alerts the oldest 27 were unreachable from the UI. Return a
page plus the total, render prev/next inside the swapped container and
keep the status/severity filters in the links. ([`83250f0`](https://github.com/DawidDykas/Agent_news/commit/83250f09cbea0998a07c47f47daf3d257495efbc))

* feat(alerts): collapse duplicate unresolved alerts

Every failing article inserted its own PROCESSING_ERROR row, so one broken
provider produced 127 identical alerts in a minute. Return the open alert
when type, severity, message and source match, and keep creating a new row
once the previous one is resolved. ([`5be2ea7`](https://github.com/DawidDykas/Agent_news/commit/5be2ea7617572c87cda24ce82274c61ee90e2eb7))

* feat(api): expose the source name on article feed items

The dashboard&#39;s recent-articles list renders article.source_name, but
ArticleFeedItem had no such field, so every row showed &#39;Unknown source&#39;
even for articles whose source exists (verified in the browser and in
the API payload keys). Add the field, populate it from the eagerly loaded
relationship (joinedload keeps it at one query) and test the list
endpoint. ([`a54874b`](https://github.com/DawidDykas/Agent_news/commit/a54874b4dd27577797ae973e4fd9ceb6b519ad1b))

* feat(api): return real article counts and alert source names

The category list hard-coded article_count=0 and the alert list
source_name=None while the UI reads the ORM relationships directly, so
API consumers always saw zeros and nulls. Count assignments with one
GROUP BY over the page&#39;s category ids and resolve the page&#39;s source ids
in a single query, keeping both lists at two statements per request.

Both API tests fail on the previous code. ([`db09905`](https://github.com/DawidDykas/Agent_news/commit/db099053c03ee2f8cca97f9cf20d10d9cfa00be9))

* feat(ai): summarize every classified article when no preferences exist

process_unprocessed_articles bailed out with &#39;no preferences&#39; and
_process_article_async skipped any article outside the preferred
categories, so a fresh install never produced summaries. Drop the join
when no preference rows exist, and let process_article(force=True) bypass
the filter so the manual &#39;Przetwórz AI&#39; action always runs.

The queue test fails without the change (articles_queued=0); a second
test pins the preference filter for the automatic path. ([`1adcfa9`](https://github.com/DawidDykas/Agent_news/commit/1adcfa98ed90f245c055e3e61eff5b60d53ccb28))

* feat(fetch): queue AI processing for each new article right after commit

New articles waited for the 60 s process_unprocessed beat before any AI
work started. _store_article now reports whether it created the row, and
_fetch_source_async enqueues process_article for those ids once the fetch
transaction is committed (queueing failures are logged, not fatal).

Integration tests cover the created/refresh split and that only new
articles are queued: both fail against the previous return type. ([`5024d38`](https://github.com/DawidDykas/Agent_news/commit/5024d3838a02c961a2e0d7232467fa1b8a90586a))

* feat(ui): add alerts management page

List alerts with status and severity filters, resolve them inline and link the page from the sidebar. ([`fef56b2`](https://github.com/DawidDykas/Agent_news/commit/fef56b287ddfaf4285513af7d506659c8d355efe))

* feat(ui): unify HTMX loading and error states

Track pending form submits, announce network failures and timeouts, mark busy targets and expose toasts as a polite live region. ([`c088db7`](https://github.com/DawidDykas/Agent_news/commit/c088db7157f1c4f6b9aa68f8c8c2174e86757d0a))

* feat(ui): add server-side i18n

Load the former client-side dictionaries as JSON catalogues, expose a Jinja t() global and render the navigation and header in the active language. ([`0a50b92`](https://github.com/DawidDykas/Agent_news/commit/0a50b92b9f39b3dc02660dbb3c1c10939a402213))

* feat(ui): add CSRF protection for UI requests

Issue a signed double-submit token cookie, expose it through a meta tag and reject unsafe non-API requests that do not echo it via X-CSRF-Token. ([`99125ff`](https://github.com/DawidDykas/Agent_news/commit/99125ff92520173867167e70a1d366f1dbf2ce5e))

* feat(ui): add provider settings and source test feedback ([`5cbfcc8`](https://github.com/DawidDykas/Agent_news/commit/5cbfcc80c1376ee0c09135b4860a112f1f25055e))

* feat(ui): add article detail and summaries views ([`7393561`](https://github.com/DawidDykas/Agent_news/commit/7393561cfefbb96c25696f4c5a998a212d0be993))

* feat(ui): rebuild source, category, and preference management ([`69cfa54`](https://github.com/DawidDykas/Agent_news/commit/69cfa54cc4c5a6a3c07d6d9cf6ddf869d105fde9))

* feat(ui): refresh layout, dashboard, and feed ([`abaf4c1`](https://github.com/DawidDykas/Agent_news/commit/abaf4c12e0a9d8ab3768122eedcaeff967616842))

* feat(ui): expand server-rendered page routes ([`cdef0a9`](https://github.com/DawidDykas/Agent_news/commit/cdef0a9d6efac2892a52360d71f22d4ca5dbfb99))

* feat(api): add article, dashboard, and AI provider endpoints ([`378b074`](https://github.com/DawidDykas/Agent_news/commit/378b074ffeab5781e1ad56e359624df9b399c56d))

* feat(services): add personalized feeds and category processing ([`d555f3d`](https://github.com/DawidDykas/Agent_news/commit/d555f3d9aa320ed29825dc4253cbd692f88bae21))

* feat(workers): configure queues, schedules, and task discovery ([`37f5e70`](https://github.com/DawidDykas/Agent_news/commit/37f5e70b980a6165d8c4e0d50d0f79932656d82b))

* feat(ai): filter processing by user preferences ([`95eea05`](https://github.com/DawidDykas/Agent_news/commit/95eea052e45f421cdd7d0973e47d85d5dc132159))

* feat(ai): make summarization resilient to short articles ([`8401e6d`](https://github.com/DawidDykas/Agent_news/commit/8401e6d007904cbd18c879df190694500adbf0cf))

* feat(ai): add multi-provider factory and preference-aware prompts ([`33830b1`](https://github.com/DawidDykas/Agent_news/commit/33830b143f941eba0fa6c658d8abb13c50fd9579))

* feat(db): add migrations for processing, settings, summaries, and classification ([`dda0447`](https://github.com/DawidDykas/Agent_news/commit/dda0447cd948b7ca7e3cf462ab34185a491e0e78))

* feat(db): track AI classification and processing metadata ([`d9f05b3`](https://github.com/DawidDykas/Agent_news/commit/d9f05b3590eee426c795f495b4a3a78e892939d0))

* feat(db): add app settings, report schedules, and category summary models ([`22ac5e9`](https://github.com/DawidDykas/Agent_news/commit/22ac5e902356e5fbf04121f1f36a1aa82f3ed6f9))

* feat(config): add AI, email, and SMTP runtime settings ([`801a040`](https://github.com/DawidDykas/Agent_news/commit/801a040caf1d3f40e344ea2f9f7bab0112179664))

* feat: Phase 5 - Professional UI with FastAPI + Jinja2 + HTMX + Tailwind

- Base template with sidebar navigation, top bar, user menu
- Dashboard with stats cards, source health, recent articles, AI usage
- Sources management: CRUD, fetch, test, toggle, modal forms
- Articles browser with filters, pagination, AI processing actions
- Categories management with grid view, seed defaults
- User preferences with weight sliders, personalized feed
- Feed page with article cards, key points, sentiment, AI actions
- Settings page: AI providers (OpenAI, Anthropic, Ollama), general settings
- HTMX-powered partial updates, Alpine.js for interactivity
- Tailwind CSS + Alpine.js + HTMX + Lucide icons
- Modal forms for create/edit/test with validation
- Toast notifications, pagination, search/filter
- All 34 tests passing ([`8f9db5c`](https://github.com/DawidDykas/Agent_news/commit/8f9db5c0cda6b3da530876a3f39d9e3d06772d32))

* feat: Phase 4 - User Preferences &amp; Personalized Feeds

- UserPreferenceRepository with user-specific CRUD operations
- UserPreferenceService with weight-based preferences
- UserPreference API: CRUD for user/category preferences with weights
- ArticleService with personalized feed logic
- Personalized feed endpoint: GET /api/v1/feed (filters by user preferences)
- Preferences API: POST/GET/PATCH/DELETE /api/v1/preferences
- User preference categories endpoint: GET /api/v1/preferences/categories
- Pagination support for feed and preferences
- User isolation via X-User-ID header
- 34 tests passing ([`01ae9eb`](https://github.com/DawidDykas/Agent_news/commit/01ae9ebb50883afb2a0cdc2ec6ecd185b2aa74f7))

* feat: Phase 3 - AI Classification &amp; Summarization with LangChain

- LangChain provider factory: OpenAI, Anthropic, Ollama with caching
- Classification chain: structured output with categories + confidence scores
- Summarization chain: map-reduce for long articles, direct for short
- Key points extraction and sentiment analysis chains
- Prompt templates with few-shot examples (Polish language)
- Celery AI tasks: process_article, process_unprocessed, regenerate_summary
- Beat schedule: process unprocessed articles every 10 minutes
- API endpoints: POST /ai/process/{id}, POST /ai/process-batch, GET /ai/task/{id}, POST /ai/regenerate-summary/{id}, GET /ai/providers
- Article processing pipeline: fetch -&gt; classify -&gt; summarize -&gt; store
- Token usage tracking and cost estimation ready
- 34 tests passing ([`f99e63e`](https://github.com/DawidDykas/Agent_news/commit/f99e63e4db4941248b3e550aaf52cd3c7557bed0))

* feat: Phase 2 - Fetching pipeline with RSS/HTML scrapers and Celery tasks

- RSS scraper (feedparser + crawl4ai fallback) with source_type=&#39;rss&#39;
- HTML scraper (crawl4ai) with content extraction, custom selectors
- ScraperRegistry protocol for extensible source_type routing
- Celery fetch tasks: fetch_source, fetch_due_sources, fetch_all_active, test_source
- Periodic beat schedule (every 5 min) for fetch_due_sources
- Article storage with deduplication by URL
- Source failure tracking and alert generation (fetch_failed, parse_error)
- API endpoints: POST /sources/{id}/fetch, POST /sources/fetch-all, POST /sources/test-fetch, GET /tasks/{id}
- Source validation improvements with test-fetch endpoint
- Session commit fix for proper transaction handling
- Tests: 18 unit + 16 integration = 34 tests passing ([`37ba683`](https://github.com/DawidDykas/Agent_news/commit/37ba683a22e1773bc29972d7f9fcc5bd1fb9b50b))

* feat: add database migrations, Docker, tests, and documentation

- Alembic: Initial migration with all tables (sources, categories, articles, alerts, summaries, user_preferences, article_categories, processing_logs)
- Docker Compose: Postgres (pgvector), Redis, Ollama profile
- Seed script: Creates 9 default categories
- Tests: Unit tests (18 passing), integration tests with conftest
- PROJECT_PLAN.md: Comprehensive project plan with phases ([`7dddfb6`](https://github.com/DawidDykas/Agent_news/commit/7dddfb6d2476dcd9834c47c61eac90bc72bed877))

* feat: implement Phase 1 foundation - core architecture

- Config: Pydantic Settings with nested configs (DB, Redis, Celery, AI, Scraper)
- Logging: Structured JSON logging with request ID context
- Database: SQLAlchemy 2.0 models (Source, Category, Article, Alert, ProcessingLog, Summary, UserPreference)
- Repositories: Generic BaseRepository + SourceRepository, CategoryRepository, AlertRepository
- Schemas: Pydantic v2 models for API with pagination support
- Services: SourceService, CategoryService, AlertService with business logic
- API v1: Health, Sources, Categories, Alerts endpoints with proper error handling
- App factory: FastAPI with CORS, exception handlers, manual route registration
- Celery: App with ping task, queues (default/fetch/ai), beat schedule placeholder
- Scraper contract: Protocol + Registry for Phase 2 extensibility
- Seed script: 9 default categories with colors/icons/keywords ([`74c3a5c`](https://github.com/DawidDykas/Agent_news/commit/74c3a5c01ab14be0bcf823c411c0a9d0bc33f45a))

* feat: Adding scrapper pipline - markdown out ([`07e60ac`](https://github.com/DawidDykas/Agent_news/commit/07e60ac452fd32c60c4bcd0b3f5b8b07317aa23b))

* feat: Add files ([`e564884`](https://github.com/DawidDykas/Agent_news/commit/e5648843082e9c37fbaa2554fbaa553340f3eeb9))

* feat: Add script autodocs ([`62ef489`](https://github.com/DawidDykas/Agent_news/commit/62ef489246f601268f72f7eedc46723351c84f2c))

### Fix

* fix(i18n): translate the summaries period labels

The general-summary caption and the section heading printed the Polish source
strings directly, so an English UI showed &#39;Ostatnie 24 godziny&#39; next to
&#39;Last 24 hours&#39; in the period select. Both now go through t(); verified on
/summaries with lang=en (body no longer contains the Polish text). ([`16f41c3`](https://github.com/DawidDykas/Agent_news/commit/16f41c3febad5dc9a8523aa22f9660f776d6f528))

* fix(ui): refresh the article table when the AI queue drains

The queue counter already polled /ai/queue-status, but the rows are rendered
once by the server: when workers summarised articles the counter dropped
while every row still said &#39;To process&#39; until a manual reload (reproduced:
counter 17-&gt;16, row unchanged for 6 s).

queue.js now emits queue:changed when the number differs, and articles.js
refetches /articles/partial with the active search/category/date filters and
the current page offset (data-offset on #articles-list). Verified live:
row flips to Processed without a reload, page 2 stays on 21-40, filters
survive the refresh.

The refresh is JS-driven on purpose: hx-vals/hx-include on the container are
inherited by the pager buttons and rewrote their offset back to 0. ([`da0c35a`](https://github.com/DawidDykas/Agent_news/commit/da0c35a7b76e5a53e25d49ae4663a2cb111d296d))

* fix(api): accept an empty resolve body and report the real default

POST /alerts/{id}/resolve declared a body model, so a bodyless POST (the
obvious call for an empty payload) failed with 422; the body is now
optional. /ai/providers returned a hardcoded openai/gpt-4o default while the
app ran opencode/deepseek — it now reads app_settings. ([`6156ea5`](https://github.com/DawidDykas/Agent_news/commit/6156ea5853dc98a22873ec9541f3a0e2d2842220))

* fix(api): filter articles from the service, not the route

/api/v1/articles hardcoded the anonymous user and ignored search/category/
date_filter (unknown query params are silently dropped), so &#39;search=Ryanair&#39;
returned everything. The filtering now lives in
ArticleService.list_articles and both the API and the UI partial use it; an
invalid date_filter (&#39;xyz&#39;) used to crash the partial with a 500 from
int() and now answers 422 for API and UI alike.

The listing deliberately ignores personal preferences: /feed is the
preference-aware view. ([`bdbc6ad`](https://github.com/DawidDykas/Agent_news/commit/bdbc6ad4e2512d31bfe201fc461048dffad8196e))

* fix(ui): revalidate static assets on every load

StaticFiles sends no Cache-Control, so the browser could reuse ES modules
heuristically: after a rebuild it kept running the previous dashboard.js
and settings.js and the fixes looked broken until a hard reload. Send
no-cache for /static/ so the ETag revalidation decides, and cover both the
static response and a normal page. ([`5f8a56a`](https://github.com/DawidDykas/Agent_news/commit/5f8a56ac95f2ab9ddcb2f8c4238caf1ff992e5e3))

* fix(ui): bound the pagination query parameters

/alerts/partial?offset=-1 and /feed/partial?offset=-1 reached Postgres and
returned 500 (&#39;OFFSET must not be negative&#39;); limit was unbounded, so
?limit=5000 rendered thousands of rows. Declare the six paginated
endpoints with Query(ge/le) and assert 422 for the invalid values. ([`42ee1d3`](https://github.com/DawidDykas/Agent_news/commit/42ee1d38ffe859c2c96516a8ba9ba70bd51f1683))

* fix(ui): raise only the toast when seeding categories

The seed response replaced the grid in place but also emitted
categoriesUpdated, which made the fresh grid fetch itself again; and the
event carried no showToast, so no toast appeared at all. Emit showToast
only and add the message (and the processing placeholder) to the en/zh
catalogues. ([`3c4ab07`](https://github.com/DawidDykas/Agent_news/commit/3c4ab07c187106de4963ea59c65c724758242e2d))

* fix(feed): let an explicit category selection bypass preferences

Filtering the feed by any category that was not in the user&#39;s preferences
returned nothing: the query intersected the chosen category with the
preferred ones, and the empty fallback only ran when no category was
picked (observed live: &#39;Technology&#39; rendered an empty container). ([`43e9bcb`](https://github.com/DawidDykas/Agent_news/commit/43e9bcb07eae96242222b17d2d037ca4d7cc6754))

* fix(ui): seed categories through the grid, not the JSON endpoint

The seed button posted to /api/v1/categories/seed with hx-target
toast-container, so the JSON array was dumped into the toast area as raw
text. Add POST /categories/seed that seeds, re-renders the grid inside
#categories-grid and raises the usual toast trigger. ([`e487a4e`](https://github.com/DawidDykas/Agent_news/commit/e487a4e74cdc5a40994c85c9beaf9a8b011c401d))

* fix(ui): format the article timestamp without microseconds

The detail header printed the raw datetime (&#39;2026-12-06
12:25:44.576697+00:00&#39;); render it as YYYY-MM-DD HH:MM and assert the
page no longer leaks fractional seconds. ([`fb753e6`](https://github.com/DawidDykas/Agent_news/commit/fb753e69dad7a2b8c09eb7636348b1ab56a2857a))

* fix(ui): translate the remaining page titles

categories, summaries, feed, preferences and settings hardcoded Polish in
their &lt;title&gt;, so an English or Chinese UI still showed &#39;Kategorie -
Agent News&#39; in the tab. Route them through t() and cover en/pl/zh. ([`1a97abe`](https://github.com/DawidDykas/Agent_news/commit/1a97abe7a6bfd1f1ac61356556e6d16ffd3595bb))

* fix(ai): keep the summary in the requested language

The editor pass ran for every language but its prompt demands natural
Polish, so an English request (ai.summary_language=en) still produced a
Polish summary — visible on the freshly generated article. The base
prompt also carried Polish grammar instructions that contradict {language}.

Run the editor only for Polish and make the base prompts language-neutral.
The new test asserts one model call for English and two for Polish. ([`7f1f6cc`](https://github.com/DawidDykas/Agent_news/commit/7f1f6cc73f0bf03c9c5eff4e6dddb468444ef379))

* fix(settings): refuse to save a provider without credentials

&#39;Dostawca i język zostały zapisane i potwierdzone&#39; only checked that the
DB row round-tripped, so the page happily stored openai/gpt-4o while no
OpenAI key existed; every summarization then failed (127 alerts).

Reject the save with 422 naming the missing key, in both the provider card
and the full settings form, and keep the previous values untouched. ([`cdcb76a`](https://github.com/DawidDykas/Agent_news/commit/cdcb76ac4523a4d7ab3b9b8c9dbd3f0fa825f0fb))

* fix(workers): stop retrying a provider that has no credentials

A missing API key is permanent for the current configuration, yet
process_article retried it three times with backoff: 29 articles became
116 attempts and 127 PROCESSING_ERROR alerts inside one minute (observed
in the worker log and the alerts table).

Raise ProviderNotConfiguredError (still a ValueError for existing
callers) and exclude it from autoretry. ([`b0eda8e`](https://github.com/DawidDykas/Agent_news/commit/b0eda8e1ccf78e7852aee64c48080251ad078240))

* fix(ui): queue article processing instead of blocking the request

&#39;Process now&#39; posted to /api/v1/ai/test-process, which ran the whole
summarization inline; the request sat pending for 20-30s (measured in the
network panel) while every other action just enqueues. Replace it with a
POST that enqueues process_article(force=True) and returns a fragment that
polls /articles/{id}/summary every 2s until the summary row exists, and
drop the synchronous endpoint.

Tests use the CSRF cookie from /dashboard and assert the enqueued call and
the polling markup. ([`6d4afb8`](https://github.com/DawidDykas/Agent_news/commit/6d4afb807e82aa6795eaa1a7c59a73bd455110ac))

* fix(ui): stop the category modal from writing the string None

Jinja renders a real None as &#39;None&#39; inside value attributes, so opening
the edit modal of a category without an icon showed value=&#34;None&#34; and
saving persisted that literal (observed in the database). Fall back to an
empty string (and to the default colour) in the template. ([`1047161`](https://github.com/DawidDykas/Agent_news/commit/1047161b125dfd916ac8989fdc4f1822c9556f70))

* fix(ui): render the dashboard sentiment badge as markup

dashboard.js interpolated a whole &lt;span&gt; into the escaping html tag, so
the tag escaped it and the card showed literal
&#39;&lt;span class=&#34;px-2 …&#34;&gt;Negative&lt;/span&gt;&#39; text (badgeCount 0 in the DOM).
Build the badge in a helper and return rawHtml with an escaped label. ([`3401451`](https://github.com/DawidDykas/Agent_news/commit/3401451ee03601a847b96dcceda66ab03dba11a4))

* fix(categories): persist priority and interval on create

The create form sent processing_priority=7 and
processing_interval_minutes=90, the handler parsed them, and
CategoryService.create_category dropped both when calling the repository,
so every new category silently fell back to 5/60 (verified in the DB).
Pass them through and cover the API payload. ([`d2167c2`](https://github.com/DawidDykas/Agent_news/commit/d2167c2606903b2a964e675ceb7b06be52c1f437))

* fix(db): apply list filters instead of dropping them

AlertRepository.list_with_filters and CategoryRepository.list_with_filters
built a filtered statement and then called paginate(), which constructs its
own SELECT from **filters and ignored the statement. Live proof: every
/api/v1/alerts filter returned the same 50 rows (source_id, severity,
is_resolved and alert_type were all ignored), and /api/v1/categories?search
returned the full list.

Add paginate_statement() and pass the prepared statement through; the two
new API tests fail on the previous code. ([`fd6bacf`](https://github.com/DawidDykas/Agent_news/commit/fd6bacfa5182d64b0797fcb33a4497c713a92ecc))

* fix(ui): keep pagination on the page URL

hx-push-url on the partial endpoints rewrote the address bar to
/feed/partial?... / /articles/partial?...; reloading then rendered a bare
fragment without the layout (empty title, no sidebar), and switching
language reloaded that fragment. Drop the attribute and guard it.

Also scope the alert source_name test to its own source: the endpoint
caps at 100 rows and the dev database already holds 127 alerts. ([`b2eea53`](https://github.com/DawidDykas/Agent_news/commit/b2eea531228087d516e13fea07176a9786989dca))

* fix(ui): re-render the feed pager with each page

The pager lived in feed.html while htmx swapped only #feed-container, so
after paging the counter kept saying &#39;1 - 20&#39; and Next kept requesting
offset=20; the third page was unreachable. Move the block into the shared
partial so both the page and the fragment render it.

The integration test asserts page two reports &#39;21 - 40&#39; and links to
offset=40; it fails against the previous partial. ([`3643c83`](https://github.com/DawidDykas/Agent_news/commit/3643c83ce48cfe3e78b7fb86e3e14aee516c23dd))

* fix(ui): serialise the feed and article filters

htmx only includes named controls in a request, so the feed category
select and the article search/category/period inputs sent no parameters
and every interaction reloaded the unfiltered list. Verified in the
browser: dispatching change on the feed select produced /feed/partial
without category until the name attribute was present.

Add the names plus a static guard for the markup. ([`86f1cb4`](https://github.com/DawidDykas/Agent_news/commit/86f1cb435e41c872ab8ac95ece67729725ee9477))

* fix(ui): count the last 24 hours of articles in UTC

get_dashboard_stats compared a naive datetime.now() with a timestamptz
column on a UTC session, so the window followed the host timezone: on
CET the counter dropped everything older than 23 h. Use
datetime.now(UTC) and import the helpers at module level.

Regression test forces TZ=Europe/Warsaw and fails on the old code
(delta 0 instead of 1). ([`76f4565`](https://github.com/DawidDykas/Agent_news/commit/76f45652961ecffd1d8a4a1fa4d4df631e3b9bbe))

* fix(ai): regenerate summaries with the saved provider, model and language

_regenerate_summary_async only read ai.summary_language from app_settings
and passed provider/model straight through, so the manual regenerate used
whatever defaults the caller left behind. Resolve all three from
app_settings (falling back to env Settings) once, before summarizing.

The new test stores opencode/kimi-k3.1-pro/pl and fails on the previous
code, where the captured provider is None. ([`a9ac169`](https://github.com/DawidDykas/Agent_news/commit/a9ac169d7100930215addf9cc2e06e979fa331db))

* fix(workers): resolve lazy task modules through importlib

__getattr__ imported each module with &#39;from app.workers.tasks import ai&#39;,
which re-entered __getattr__ and raised RecursionError, so the natural
&#39;from app.workers.tasks import ai&#39; fails. Import the submodule with
importlib so the lazy export works and cover it with a unit test. ([`87440ea`](https://github.com/DawidDykas/Agent_news/commit/87440ea657faef17d4df6cab5de39e52c42f59ab))

* fix(config): scope nested settings to their own environment prefix

Each nested group inherited BaseSettings without a prefix, so plain
environment variables bled into the configuration: $USER became
database.user and email.username, $HOST/$PORT/$PASSWORD/$DB could
override the Redis connection. Prefix every group with its compose key
(DATABASE__, REDIS__, CELERY__, AI__, SCRAPER__, EMAIL__) and keep the
flat OPENAI_API_KEY/ANTHROPIC_API_KEY/OPENCODE_API_KEY fallbacks through
AliasChoices.

With the leak closed a bare pytest run needs no DATABASE__* overrides:
133 tests pass instead of 12 failures and 42 errors. ([`9927351`](https://github.com/DawidDykas/Agent_news/commit/99273512e84505ac0ddea605d4ad33fde6639ed8))

* fix(db): import func at module level for preference counts

UserPreferenceRepository.count_by_user() raised NameError because func was
imported only inside paginate_by_user(); promote the import to the module so
both methods share it and add repository tests for the count and the paged
listing. ([`a11a76d`](https://github.com/DawidDykas/Agent_news/commit/a11a76d47cf862f77ff4725c053d4c47f17a69a8))

* fix(api): stop the UUID route from shadowing /preferences/categories

GET /api/v1/preferences/categories matched the /{category_id} route first,
so FastAPI tried to parse &#34;categories&#34; as a UUID and returned 422. Declare
the static route before the parameterised one and cover it with an
integration test that creates, lists and deletes a preference. ([`ddf71ea`](https://github.com/DawidDykas/Agent_news/commit/ddf71ea684323024c73f35b83df844ff838679e4))

* fix(ui): regenerate feed summaries from the UI

Replace the invalid HTMX POST with the existing task-polling helper and match both feed actions in the click delegate. ([`a67751c`](https://github.com/DawidDykas/Agent_news/commit/a67751c2785df62dd7eaa8678d25f3e1b11e652b))

* fix(ui): update preference weights immediately

Repair the preference card markup and update the displayed weight after a successful slider change. ([`353e297`](https://github.com/DawidDykas/Agent_news/commit/353e2977c1a5752729a01aacee9860105a3f328b))

* fix(ui): refresh categories from the empty state

Give the empty placeholder the same HTMX trigger as the populated grid so the first category appears immediately. ([`2a801cc`](https://github.com/DawidDykas/Agent_news/commit/2a801cc378f3ec5e7f31f700c10c1a217b241a18))

* fix(ui): remove deleted article rows without a reload

Route HTMX deletes through a UI endpoint that returns an empty 200 response, since a 204 leaves the table row untouched. ([`de3fdf8`](https://github.com/DawidDykas/Agent_news/commit/de3fdf8d8c92d98811cb06730069a89ee3371a3d))

* fix(ui): refresh preferences from the empty state

The first preference left the empty placeholder in place because only the populated grid listened for preferencesUpdated. Give the empty state the same HTMX trigger so the grid appears without a reload. ([`1ef816a`](https://github.com/DawidDykas/Agent_news/commit/1ef816a256b0af5aae1ceb9642e0be36e982aa31))

* fix(ui): restore full-page navigation from the sidebar

HTMX swapped only #main-content, so page scripts in the scripts block never executed and left dashboard placeholders on first navigation. Use normal links and guard against partial main-content navigation. ([`27611f9`](https://github.com/DawidDykas/Agent_news/commit/27611f91620c195106ceade291ec8ad4232b96a1))

* fix(ui): localize settings save confirmations

Translate the provider and settings success messages with the active UI language instead of returning Polish text to every locale. ([`4dd8d24`](https://github.com/DawidDykas/Agent_news/commit/4dd8d243731a38f31a94746afb51e66842bc1204))

* fix(workers): skip SMTP login without credentials

Mailpit and other unauthenticated relays reject AUTH; only log in when both username and password are configured. ([`afb88d3`](https://github.com/DawidDykas/Agent_news/commit/afb88d3d2d5647aab98c399011850e09c4247143))

* fix(ai): allow explicit API keys in provider factory

Pop api_key from kwargs before passing it to ChatOpenAI and ChatAnthropic so callers can override the configured key. ([`64889df`](https://github.com/DawidDykas/Agent_news/commit/64889dfbceab802d3f1a64cf2c2b1e6d2adec921))

* fix(ui): expose the translation catalogue to templates

Register catalog_for and the translation_catalog Jinja global used by the client-side message helper. ([`ca2fec8`](https://github.com/DawidDykas/Agent_news/commit/ca2fec8614143f4236699bb81494f3107742aa9d))

* fix(ui): improve accessibility and dark mode

Associate labels with controls, add a skip link and focus-visible ring, trap and restore focus in modals, announce status changes and respect reduced motion. ([`4dfac04`](https://github.com/DawidDykas/Agent_news/commit/4dfac0494526362fdd76b439df2a48946af96143))

* fix(ui): render dynamic content safely

Escape every interpolated value in client-side HTML rendering, validate colors, restrict article links to http(s) and replace inline model delete handlers with data attributes. Adds static safety guards. ([`4b52dea`](https://github.com/DawidDykas/Agent_news/commit/4b52dea652685484d6c4c25c55f467663cce0f72))

* fix: fix Page model usage, fix UI template rendering, fix dashboard

- Fix Page model usage in services (pass limit/offset directly)
- Fix dashboard template (add missing endblock)
- Fix Jinja2 template rendering by manual rendering
- Fix dashboard stats SQL (use datetime instead of func.interval)
- All 34 tests passing ([`ede968d`](https://github.com/DawidDykas/Agent_news/commit/ede968d89811e64bc66bad21a5f7b97c6d480ff9))

* fix: lazy imports for AI tasks, fix Celery Redis URL, fix SSL imports

- Lazy imports in tasks/__init__.py to avoid SSL issues with optional AI deps
- Fix Celery broker/result backend URL conversion to string
- Format with black
- All 34 tests passing ([`292bc41`](https://github.com/DawidDykas/Agent_news/commit/292bc41870d4569d6867f88ebdb78c588b2bb234))

* fix: Format code with Black ([`732bbe0`](https://github.com/DawidDykas/Agent_news/commit/732bbe0a31c226f940393def3cd8b7995cdcfd43))

* fix: Format code with Black ([`229eb51`](https://github.com/DawidDykas/Agent_news/commit/229eb5138ec43c6325ff7275a125de168e57ba36))

* fix: Adding black ([`0c2b5a3`](https://github.com/DawidDykas/Agent_news/commit/0c2b5a3a29008acb235a9d2328008707a9303d4c))

* fix: Adding black ([`8ee4632`](https://github.com/DawidDykas/Agent_news/commit/8ee4632d72ac073f45d023650a3621d8057a215b))

* fix: Adding ruff and black ([`315e4da`](https://github.com/DawidDykas/Agent_news/commit/315e4da31860b83d6187c32068426cb6e07aecc1))

* fix: Adding ruff and black ([`653ed06`](https://github.com/DawidDykas/Agent_news/commit/653ed06009ac68dc4969e94bc5cdb92d7ec48c4d))

* fix: Adding ruff and black ([`16ce8b4`](https://github.com/DawidDykas/Agent_news/commit/16ce8b48a0737a7818a13a0035976883b7dd4dbe))

* fix: Adding ruff and black ([`028efa9`](https://github.com/DawidDykas/Agent_news/commit/028efa91d3a387c3fc33313ba24c99533be33fee))

* fix: packages ([`65d0195`](https://github.com/DawidDykas/Agent_news/commit/65d0195ad21df70235461663f048647471c361e1))

* fix: packages ([`c3f9743`](https://github.com/DawidDykas/Agent_news/commit/c3f97438d8af9c1db2f38873d9e44c7cb5daa883))

* fix: packages ([`f737ce2`](https://github.com/DawidDykas/Agent_news/commit/f737ce259f30dbe10348ef886ad3b74482c816a9))

* fix: Workflows autodocs ([`6ea8589`](https://github.com/DawidDykas/Agent_news/commit/6ea8589fa058a26699f251de28fece2fdde5b0cb))

* fix: Workflows autodocs ([`02defde`](https://github.com/DawidDykas/Agent_news/commit/02defde2db534a02c6778090e3a07b126c69bea9))

* fix: Workflows autodocs ([`43e2beb`](https://github.com/DawidDykas/Agent_news/commit/43e2bebbddb2cf820d3f1d171898d4831388f2e2))

* fix: Workflows autodocs ([`2ec762b`](https://github.com/DawidDykas/Agent_news/commit/2ec762b061573123ca4bae8910cd58d4341f9fdb))

* fix: Workflows autodocs ([`d9ea987`](https://github.com/DawidDykas/Agent_news/commit/d9ea987ccac02f7093f411c02517dc6e470e3ca3))

### Performance

* perf(db): index the category side of feed and preference lookups

Feeds filter article_categories by category_id and the AI pipeline scans
user_preferences with DISTINCT category_id, but neither column had an
index: every request sequentially scanned the association table (2,273
buffers) or the preference table (2,469 buffers).

Measured on a 200k-row scratch database (alembic upgrade head, VACUUM
ANALYZE, median of five runs):
- feed, one category:      51.2 ms -&gt; 46.6 ms (Bitmap Index Scan)
- feed, three categories:  70.5 ms -&gt; 62.4 ms
- DISTINCT category_id scan: 37.5 ms -&gt; 16.0 ms, 2,469 -&gt; 174 buffers ([`704af74`](https://github.com/DawidDykas/Agent_news/commit/704af743142fd6b129a73382c997a4e607a2e904))

### Refactor

* refactor(ui): give the template view models real types

Nine paginated handlers built their context with
type(&#39;obj&#39;, (object,), {...})(), and get_dashboard_stats returned an
anonymous object documented as :rtype: object. Replace both with frozen
dataclasses (Pagination, DashboardStats) so the attributes the templates
read are declared. ([`25e6ec1`](https://github.com/DawidDykas/Agent_news/commit/25e6ec1fcd78a7894a8d0ee895e4c6d8b94630fd))

* refactor(ai): remove the Ollama provider

Drop the enum value, factory, endpoints, settings UI, translations, dependency and Compose service. Default to OpenAI/gpt-4o and keep regression tests asserting the provider and routes are gone. ([`a2ab148`](https://github.com/DawidDykas/Agent_news/commit/a2ab1487cdf5b0a67eae1d51ed927650a2504529))

* refactor(ui): migrate UI strings to server-side translations

Wrap template text and client messages in t(), expose the catalogue to JavaScript and remove the client-side translation engine and mutation observer. ([`e2c458f`](https://github.com/DawidDykas/Agent_news/commit/e2c458f2a8e5a535f590844c8e827eadfe3aee69))

* refactor(ui): modularize settings, preferences and summaries scripts

Finish moving page scripts into ES modules, replace the remaining inline handlers with delegated data-action attributes and pass server state through a JSON bootstrap block. ([`bf159c9`](https://github.com/DawidDykas/Agent_news/commit/bf159c998f3f25900bb4248df6915476b68e396f))

* refactor(ui): modularize dashboard, articles and feed scripts

Move inline page scripts into ES modules and replace inline onclick handlers with delegated data-action attributes. ([`e8c3fc1`](https://github.com/DawidDykas/Agent_news/commit/e8c3fc15b37cfd50e6659e3f86a9cb537e609a41))

* refactor(ui): extract shared frontend modules

Move the global script out of base.html into ES modules for DOM escaping, HTTP/CSRF, i18n, toasts, theme, queue polling, HTMX wiring and Alpine, with a temporary window bridge for inline page scripts. Add a favicon. ([`f0f9e01`](https://github.com/DawidDykas/Agent_news/commit/f0f9e0142d7a6cd01f8825a5317386a76fbb3918))

* refactor(ai): dispatch providers through an enum

Replace the provider if/elif chain with an LLMProvider enum and a builder dispatch table. Behaviour is unchanged. ([`a119e42`](https://github.com/DawidDykas/Agent_news/commit/a119e428189742c81ddb43ea2c98b6e82c9196aa))

### Style

* style(ui): widen the source column so names are not truncated

The source cell had 101 px (69 px of content) while &#39;BBC worls news&#39; needs
113 px, so every row showed &#39;BBC wor...&#39;. Source 9% -&gt; 13% and title 24% -&gt; 20%
(268 -&gt; 192 px, still two clamped lines). Measured: source span scrollWidth ==
clientWidth == 113 px, table overflow still 0. ([`1cd7c8d`](https://github.com/DawidDykas/Agent_news/commit/1cd7c8d4a7340acb43eb5d29f421ea2686047d6a))

* style(ui): fit both tables on a 1280 px laptop

Article table min width 1000 -&gt; 900 px and the sources table 1060 -&gt; 950 px,
with the actions column absorbing the freed space (14% / 22%) and the article
action cell using pl-2 pr-3. Measured: no horizontal scroll at 1440 (1118 px)
or 1280 (958 px), scroll only on a 390 px phone; action icons stay inside
their column in every case. ([`a6c6dfd`](https://github.com/DawidDykas/Agent_news/commit/a6c6dfd46e5b04d5621dde73352408de1279e255))

* style(feed): readable card text and de-duplicated card markup

Feed cards now cap summary and key-points at max-w-prose (both 595 px inside
the 1070 px card) instead of 1070 px lines, and the two dates are separated by
a middot with a title on each value.

feed.html duplicated the card loop and the pager that
partials/feed_articles.html already renders, so edits to the partial never
reached /feed; the page now includes the partial inside #feed-container.
Verified: 20 cards on page 1, Next -&gt; &#39;Pokazano 21 - 22 z 22&#39; with the URL
still /feed and the sidebar intact. ([`e931318`](https://github.com/DawidDykas/Agent_news/commit/e9313185c091b122aeb13de1c4712cbe5145aa4f))

* style(ui): align tables and article typography

Articles table: table-fixed with proportional columns, single-line dates
(whitespace-nowrap tabular-nums), two-line title clamp, narrow source column
with truncate, action icons inside their own column. Row height 245 -&gt; 92-112 px
at 1440 px, table no longer overflows its wrapper (1218 -&gt; 1118 px), and the
three row actions render at x 1267/1311/1355 inside a 1247-1407 column.

articles.html no longer duplicates the table markup: it includes
partials/articles_table.html (the two copies had drifted, the inline one had
stray closing divs around the title cell). Its two action buttons and the queue
label no longer wrap.

Sources table: same fixed layout, name and URL truncate on one line instead of
wrapping to three, dates single line, headers no longer collide, five action
icons fit their column (rows 61 px, was 78/112 px).

Article detail: title and action button share a flex row with min-w-0/shrink-0
so &#39;Process now&#39; stays on one line (126x40 px), meta row uses consistent gaps,
summary and content are capped at max-w-prose with relaxed leading.

Source modal: fetch-interval field no longer sits in a half-empty two-column
grid (192 px + hint), new hint translated to en/zh. ([`efc9498`](https://github.com/DawidDykas/Agent_news/commit/efc9498f7ca98c18df2dd68aa875e46eafa99840))

### Test

* test(cli): snapshot and restore the anonymous preferences

The adoption test deleted every user_id=&#39;anonymous&#39; row from the shared
database and left &#39;Adopt ...&#39; categories behind, which cost the operator&#39;s
own preference row. Snapshot the rows, run the assertion and put them back
(with their original ids) in a finally block. ([`ffbac52`](https://github.com/DawidDykas/Agent_news/commit/ffbac520e60beeb8ec5d55b2a559778a91d76677))

* test(ui): pin the debug traces on the polling and alerts paths

caplog asserts that /articles/{id}/summary reports pending and that the
alerts page logs the effective status/severity filters, so the debug lines
cannot silently disappear. ([`4c7c95b`](https://github.com/DawidDykas/Agent_news/commit/4c7c95b37c86749220787bc7c2e12879782f4497))

* test: keep fake sources out of the deployed beat&#39;s reach

The beat polls the same database the suite uses, so ACTIVE fixture sources
with .test hostnames became due immediately and produced &#39;Fetch failed:
Name or service not known&#39; alerts during test runs (14 of them, two even
after the alert fixes). Stamp last_fetched_at=now() on every fixture
source, including the ones created through the API, so only a direct
worker call can touch them.

Verified: a full suite now leaves 1 source, 10 categories and 0 alerts. ([`2a2f5e4`](https://github.com/DawidDykas/Agent_news/commit/2a2f5e409136baeac40ea88305b90343022702f3))

* test(settings): restore the scraper rows after the general settings test

The fixture deleted scraper.* from the shared database and left it empty,
wiping the values saved from the UI. Snapshot, clear for the test, then
put the previous rows back; a suite run now leaves the live values intact
(verified: 45 minutes and the canonical user agent survive pytest). ([`28e37e8`](https://github.com/DawidDykas/Agent_news/commit/28e37e8135157b9a5bd505eecf302c5340edd824))

* test: restore the settings rows the tests overwrite

Both tests write into the shared development database and left
ai.default_provider=openai (with no key) and scraper.user_agent behind,
which broke the running app&#39;s summarization after a suite run. Snapshot
and restore the affected app_settings rows. ([`da98396`](https://github.com/DawidDykas/Agent_news/commit/da98396c55f42e87c10c845921d5585540ab9b99))

* test(scrapers): cover RSS/Atom parsing and HTML extraction

Both parsers were the weakest modules in the suite (rss 25%, html 19%)
because every path goes through the network. Cover the parsing seams
directly: feed XML through a stubbed httpx client, crawl results through
a plain object.

Mutation check: dropping the missing-link guard, the markdown preference
or the custom content selector fails three of the new tests.

Coverage: rss_scraper 25% -&gt; 89%, html_scraper 19% -&gt; 72%, total 63% -&gt; 66%. ([`dcbb715`](https://github.com/DawidDykas/Agent_news/commit/dcbb7155fe00a65dfe8ad65b2c9f77a09f42c45c))

* test(config): make the settings tests independent of ambient env

crawl4ai calls load_dotenv() at import time, so after the integration
tests run the .env values (EMAIL__HOST=mailpit, EMAIL__PORT=1025) are
present in os.environ and the default-value assertions flipped. Clear
the prefixed keys under test before asserting. ([`6b13af2`](https://github.com/DawidDykas/Agent_news/commit/6b13af28ba798976448977abd0501e6ea9620bd0))

* test(ui): guard reactive list behaviour ([`a1fe692`](https://github.com/DawidDykas/Agent_news/commit/a1fe692b4e154b02bad54817596495d8015f1d5d))

* test(api): cover articles, dashboard, and AI providers ([`53ddf56`](https://github.com/DawidDykas/Agent_news/commit/53ddf56c042e21094d5033dd63d3d71d94874213))

### Unknown

* Rearrange sections in README for clarity ([`fc055bf`](https://github.com/DawidDykas/Agent_news/commit/fc055bf2ee808b659400dcddfd475646627c799b))

* Delete docs/screenshots/summaries.png ([`76503a5`](https://github.com/DawidDykas/Agent_news/commit/76503a5b324f4be6c86e83c214fa024214f92d07))

* Change license from Apache 2.0 to Educational Use Only

Replaced Apache License 2.0 with Educational Use Only License version 1.0. Updated terms, definitions, and restrictions to reflect the new licensing model. ([`2ec54b2`](https://github.com/DawidDykas/Agent_news/commit/2ec54b253242eff93ab5c8e842c81349432c5c88))

* Implement auto-commit for Black code formatting

Add step to commit and push code formatted with Black ([`b10382d`](https://github.com/DawidDykas/Agent_news/commit/b10382db5569b89a4c5a4f655d3d73baacde3535))

* Initial commit ([`4450b3e`](https://github.com/DawidDykas/Agent_news/commit/4450b3e587f5aa49012c88726c4e39bc4b495a0e))
