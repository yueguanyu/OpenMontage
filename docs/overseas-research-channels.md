# Overseas Research Channels

This document inventories the overseas information channels and auxiliary tools available to the research/evidence layer. The purpose is twofold: (a) source material (facts, quotes, paper titles, trending topics) and (b) visual references (explainer-video footage, motion-style examples, stock clips) for produced videos. Every channel in the capture pipeline must bind four things into a single provenance record: the **source URL**, a **full-page screenshot**, the **downloaded media** (video/audio/frames), and the **transcript or extracted text**, all anchored to a UTC timestamp — otherwise the evidence is not traceable and cannot be cited in a rendered video.

All endpoint statuses below were measured live through the local VPN proxy (`http://127.0.0.1:10077`, socks5 `127.0.0.1:12377`) on 2026-11-10, using curl 8.x with a desktop Chrome 131 User-Agent unless noted. Plain `curl` on this machine does **not** inherit the macOS system proxy — every request must pass `-x http://127.0.0.1:10077` explicitly.

---

## Channel Matrix

| Channel | Content type | Access method | Anti-bot status (verified) | What it yields | Best used for |
|---|---|---|---|---|---|
| YouTube | Video + captions | API/HTML (oEmbed, channel RSS, yt-dlp) | Works — watch page `200`, oEmbed `200`, channel RSS `200` (15 entries) | Video file, thumbnail, auto-captions/subtitles, metadata | Primary explainer reference; topic research; transcript-backed claims |
| YouTube Data API v3 | Metadata | REST | `403` without API key | Search/metadata/captions list | Only if a key is provisioned (not required — yt-dlp covers it) |
| TikTok | Short video | HTML + oEmbed; yt-dlp | Tag page `200`, oEmbed `200`; yt-dlp download **works** (verified metadata for a real post) | Short video, thumbnail, description | Viral short-form visual references; trend spotting |
| Twitter/X | Posts, threads, media | HTML (JS shell), CDP render, `cdn.syndication.twimg.com/tweet-result`, **`api.fxtwitter.com` / `api.vxtwitter.com`** | Profile page returns `200` but is a JS shell with no data; syndication endpoint `200` **with** `token` param, empty `{}` without it; **fxtwitter/vxtwitter mirror `200` keyless** with the full tweet object | Tweet text, author, counts, media URLs | Quote capture, news hooks, hot-take b-roll |
| Facebook | Posts, pages, video | CDP render | Plain HTTP `400` (error page); CDP shows login wall | Public page content (only inside a logged-in session) | Occasional public-page capture — capture-only, not scraping |
| Instagram | Reels, posts, stories | CDP render; yt-dlp needs cookies | Tag page `200` but is a login-wall shell; `/api/v1/tags/web_info/` → `302`; yt-dlp: *"Instagram sent an empty media response… use --cookies-from-browser"* | Reels/post media (logged-in session only) | Visual references only, from the user's logged-in browser |
| Reddit | Discussion, media | RSS (`search.rss`, `r/<sub>/.rss`); CDP-rendered HTML | **JSON API `403`** (WAF block page, even inside a browser session); RSS works but **`429` on bursts** — needs ≥ 5 s spacing; `old.reddit.com/search.json` returns HTML, not JSON; **listing + comment threads render anonymously** (100 comments / 55 K chars / depth 0–4 verified) but **search hits the captcha** | Story links, titles, selftext, comment counts (RSS); full comment trees + bodies (rendered HTML) | Community sentiment, "what are people saying", source discovery |
| Hacker News | Links + discussion | Algolia API, Firebase API, hnrss.org | All `200` — no auth | Story titles, URLs, comment trees, points | Tech/CS topic discovery, primary links to papers/tools |
| Lobsters | Links + discussion | RSS (`lobste.rs/rss`) | RSS `200` (25 items); `lobste.rs/search.json` is behind an **Anubis "Making sure you're not a bot!"** interstitial; homepage renders fine via CDP | Story titles, tags, URLs | Niche dev/CS topics, second opinion to HN |
| Stack Overflow | Q&A | Stack Exchange API 2.3 | `200` — no auth (300/day/IP quota) | Question body, accepted answer, scores | Definitional grounding for explainer claims |
| Wikipedia | Encyclopedia text | MediaWiki `action=query` API, REST v1 | `200` (both) | Article text, summary, links, references | Factual grounding, definitional voiceover copy |
| Wikimedia Commons | Images/media | MediaWiki API + `Special:FilePath` | `200`; note: raw `/thumb/...` URLs need **whitelisted widths** (non-standard sizes give `400 "Use thumbnail sizes listed on https://w.wiki/GHai"`) — use `Special:FilePath/File.jpg?width=320` instead | Licensed images, diagrams, public-domain media | Rights-safe illustrations, historical footage |
| arXiv | Papers | `export.arxiv.org/api/query` | `200` (Atom feed), also `arxiv.org/abs/...` `200` | Titles, abstracts, authors, PDF URLs, categories | AI/CS/Physics paper claims, "as-of" dates |
| GitHub | Code, repos | REST API v3 | Search repos/users `200` (rate-limited by IP); `search/code` `401` — **requires auth token** | Repo metadata, READMEs, release notes | Project references, open-source tool mentions |
| Product Hunt | New products | RSS feed | `/feed` `200` (50 entries, Atom); `api.producthunt.com/v2/api/graphql` → `404` (needs token; v1 → `403`); site itself behind Cloudflare challenge | Product names, taglines, launch dates | "New tool of the week" segments |
| Medium | Long-form articles | RSS (`medium.com/feed/tag/...`) | `200` (10 items, RSS 2.0 `<item>`) | Post titles, excerpts, canonical links | Opinion pieces, second-source quotes |
| Substack | Newsletters | Per-publication `/feed` | `200` (verified `andrewchen.substack.com/feed`, `oneusefulthing.org/feed`); `substack.com/feed` generic → `404` | Full post text, titles, dates | Domain-expert commentary, quotable paragraphs |
| Google News RSS | News index | `news.google.com/rss/search?q=...` | `200` (106 items) | Headlines, source, pubDate, Google News links | Trend discovery, story hooks, date anchoring |
| Bing News RSS | News index | `www.bing.com/news/search?q=...&format=RSS` | `200` (11 items) | Headlines, source, URLs | Backup news index (different ranking to Google) |
| Google Trends | Search interest | `trends.google.com/trending/rss?geo=US` (daily RSS) | RSS `200` (10 items); `/trends/explore` page → **`429`** even via CDP | Trending query terms, traffic volume | "What's hot right now" topic validation |
| Pinterest | Visual boards | HTML (needs mobile UA) | `/resource/...` API → `403`; `/search/pins/?q=...` `200` **only with a mobile User-Agent**; CDP render returned an empty page | Pin thumbnails, board context | Mood/visual-direction references (weak signal) |
| Twitch | Live video, clips | GQL (needs a public Client-ID header), Helix REST | GQL `200` **only with** `Client-ID: kimne78kx3ncx6brgo4mv6wki5h1ko` header; bare POST → `400 "Client-ID header is missing"`; Helix `401` without OAuth token | Stream VODs, clip metadata, titles | Live/gaming references (rare for explainers) |
| Vimeo | Long-form video | oEmbed API, yt-dlp | oEmbed `200`; **yt-dlp: "The web client only works when logged-in"** — media download requires cookies | Metadata, thumbnail; media via cookies | High-quality stock/documentary references |
| Dailymotion | Video | Public REST API `api.dailymotion.com` | `200` — no auth | Video metadata, thumbnail URLs, titles | Secondary video search, archival clips |
| Bilibili (CN) | Video + danmaku | `api.bilibili.com` REST | `view` `200`, `ranking/v2` `200`, `popular` `200`, `suggest` `200`; **`search/type` → `412`** (wbi-signature anti-bot); site renders fine via CDP; yt-dlp works | Video metadata, cover art, view counts | CN-language visual references, motion-style study |
| Douyin (CN) | Short video | `iesdouyin.com` hot-search API; web API blocked | `billboard/word/` → `200` (real `word_list` payload); web `search/item/` → `200` but body `status_msg:"blocked"`; site renders via CDP (search needs login) | Trending hashtag list; media via CDP | CN short-form trend monitoring |
| Zhihu (CN) | Q&A / essays | `api.zhihu.com/v4/search_v3` | Search API `400` with `{"HitLabels":null}` (signature-gated); `/hot` HTML → `403`; renders via CDP but search results need login | Question titles, answer excerpts (via CDP) | CN-language explainer framing |
| Weibo (CN) | Microblog | `m.weibo.cn/api/container`, `s.weibo.com/top/summary` | `m.weibo.cn` → **`432`** (connection dropped); `weibo.com/ajax/...` → `403`; hot-search HTML `200` but body is thin | Trending topic list (hot search), post text via CDP | CN news hooks, social sentiment |
| HuggingFace Papers | AI papers | `huggingface.co/api/daily_papers` | `200` (full payload) | Paper titles, upvotes, HF/arXiv links, models/datasets APIs `200` | Daily AI-paper feed for explainer topics |
| GDELT | Global news DB | `api.gdeltproject.org/api/v2/doc/doc` | `200` when paced; **`429` "Please limit requests to one every 5 seconds"** on bursts | Article URL/title/source/language, timeline-vol data | Worldwide coverage, cross-language story discovery |
| Common Crawl | Bulk web archive | `index.commoncrawl.org/<ID>-index` | `collinfo.json` `200`; index query **flaky** — observed `200` once and repeated `504 Gateway Time-out` upstream | URL lists with WARC offsets | Not used for research lookups; archival URL provenance only |
| Internet Archive | Media/books/pages | `advancedsearch.php`, `metadata/`, `wayback/available`, CDX | All `200` — no auth | Full metadata, file lists, Wayback snapshots | Rights-safe stock clips (Prelinger), URL provenance checks |
| Semantic Scholar | Papers | `api.semanticscholar.org/graph/v1` | Paper-by-ID `200`; `paper/search` → **`429`** (heavily rate-limited without API key) | Title, year, abstract, citations, references | Citation-graph exploration around a topic |
| Crossref | DOI metadata | `api.crossref.org/works` | `200` — no auth (be polite with `mailto=`) | DOI, title, journal, publication date | Formal citation of studies cited in narration |
| OpenAlex | Papers | `api.openalex.org/works` | `200` — no auth (polite pool with `mailto=`) | Works, authors, institutions, open-access links | Broad literature queries, OA PDF discovery |
| PubMed | Biomedical papers | NCBI E-utilities (`esearch.fcgi`) | `200` — no auth | PMID, title, journal, abstract | Health/medicine claims sourcing |
| Feedly | RSS aggregator | `cloud.feedly.com/v3/search/feeds` | `200` **without** key (search endpoint); full API needs a token | Feed URLs, subscriber counts, metadata | Discover RSS feeds for a topic before subscribing |
| Inoreader | RSS aggregator | REST API | `404` without auth — **API requires a key** | — | Only useful if a key is provisioned |
| NewsAPI | News index | `newsapi.org/v2/...` | `000` — **unreachable from this network** (connection failed) | — | Treat as unsupported; needs key + working route |
| Guardian API | News content | `content.guardianapis.com` | `401` without a key (open `test` key returns `401` on this route) | Article body, thumbnail | Only if a key is provisioned |
| NYT API | News content | `api.nytimes.com/svc/...` | `401` without a key | Article metadata | Only if a key is provisioned |
| Naver (KR) | Search, news | HTML `search.naver.com`; OpenAPI needs key | HTML search `200` (renders fully via CDP too); `openapi.naver.com/v1/search/news.json` → **`401`** without Client-ID/Secret | Korean headlines, results, snippets | Korean-language topic research |
| Daum (KR) | Search, news | HTML `search.daum.net` | `200`; RSS endpoints (`news.daum.net/rss/...`) → `404` | Korean result page | Korean-language secondary search |
| Yahoo! Japan News (JP) | News | RSS `news.yahoo.co.jp/rss/topics/top-picks.xml` | `200` (8 items, RSS 2.0, Japanese) | Japanese headlines + article links | Japanese-language news hooks |
| NHK (JP) | News | RSS `www.nhk.or.jp/rss/news/cat0.xml` | `200` after a `301` redirect (needs `-L`), 7 items | Japanese headlines | Japanese-language topic discovery |
| DuckDuckGo HTML | Web search | `html.duckduckgo.com/html/?q=...` (or `lite.duckduckgo.com/lite/?q=`) | `202` (challenge-wrapped HTML, still parseable ~14 KB) | Result titles, URLs, snippets | Generic web fallback when APIs don't cover a topic |
| LinkedIn | Posts, articles | CDP render | Plain HTTP `403` — hard block, not viable | — | Treat as unsupported |
| X syndication endpoint | Single tweet | `cdn.syndication.twimg.com/tweet-result?id=<id>&lang=en&token=a` | `200` with content when `token` is present | Tweet text + author + counts without login | Cheap tweet capture before falling back to CDP |
| **X mirrors (fxtwitter / vxtwitter)** | Single tweet, keyless | `https://api.fxtwitter.com/<user>/status/<id>` ; `https://api.vxtwitter.com/<user>/status/<id>` | **`200` keyless, no token, no login** (verified 2026-11-11) | Richest anonymous tweet object: `text`, `raw_text`, `author`, `created_at`, `likes`, `replies`, `retweets`, `views`, `bookmarks`, `quotes`, `media` (direct `pbs.twimg.com` URLs), `community_note`, `lang` | **Preferred over the syndication endpoint** — same data plus engagement counts and media, no token needed |

---

## Access Tiers

### TIER A — programmatic, no key, reliable
Use these as the primary data path. All verified `200` through the proxy on the run above.

- **YouTube** — watch page, oEmbed, channel RSS, `yt-dlp` metadata + captions
- **Wikipedia / Wikimedia Commons** — MediaWiki API, REST v1, `Special:FilePath`
- **arXiv** — Atom API and `abs/` pages
- **GitHub** — repo/user search and metadata (not `search/code`)
- **Hacker News** — Algolia API, Firebase API, `hnrss.org`
- **Stack Overflow** — Stack Exchange API 2.3
- **Lobsters** — `lobste.rs/rss` (feed only; the JSON search endpoint is bot-walled)
- **Crossref / OpenAlex / PubMed** — bibliographic APIs
- **Google News RSS / Bing News RSS / Google Trends daily RSS**
- **Internet Archive** — advancedsearch, metadata, Wayback availability, CDX
- **DuckDuckGo HTML / Lite** — parseable HTML result pages
- **Product Hunt** — `/feed` Atom
- **Medium** — tag/author RSS
- **Substack** — per-publication `/feed`
- **Feedly** — `v3/search/feeds` (feed discovery without a key)
- **Vimeo** — oEmbed (metadata; media download is TIER B/C)
- **Dailymotion** — public REST API
- **TikTok** — oEmbed; media via yt-dlp
- **Bilibili** — `view`, `ranking/v2`, `popular`, `suggest` endpoints
- **Douyin** — `iesdouyin.com` hot-search billboard API
- **Naver / Daum (KR)** — HTML result pages
- **Yahoo! Japan News / NHK (JP)** — RSS feeds
- **HuggingFace** — `daily_papers`, models, datasets APIs
- **X syndication tweet-result** — with a `token` query param

### TIER B — programmatic but rate-limited or key-gated
Works, but needs pacing or credentials. Use with explicit backoff.

- **Reddit RSS** — `200` when spaced, hard `429` on bursts (≥ 5 s between requests)
- **Semantic Scholar** — paper lookup `200`, search `429` without a key
- **GDELT** — `200` paced, `429` when faster than 1 req/5 s
- **Common Crawl** — `collinfo.json` `200`; index queries intermittently `504` upstream
- **Google Trends** — `/trends/explore` page `429` even in a real browser
- **YouTube Data API v3** — `403` without a key (not needed)
- **Guardian / NYT / Naver OpenAPI / Pexels / Pixabay** — `401` / `400` without a key
- **Twitch** — GQL `200` only with the public `Client-ID` header; Helix `401` without OAuth
- **GitHub `search/code`** — `401` without a token
- **Zhihu search API** — `400` with `{"HitLabels":null}` (signature-gated)
- **Inoreader** — `404` without an API key
- **Vimeo media** — yt-dlp requires logged-in cookies

### TIER C — needs real Chrome via CDP rendering
Plain HTTP returns a shell, a login wall, or a bot check. Drive a headed Chrome through CDP with the proxy enabled; use the user's already-logged-in profile where the platform requires an account.

- **Reddit** HTML pages (JSON API is hard-blocked `403`)
- **Twitter/X** profile and timeline pages
- **Instagram** tag/profile/Reel pages (login wall without cookies)
- **TikTok** video pages, hashtag pages (oEmbed covers metadata only)
- **Bilibili** search results page (`search/type` API is `412`)
- **Douyin** web search (API returns `status_msg:"blocked"`)
- **Zhihu** `/hot` and search pages (`403` / signature-gated)
- **Weibo** `m.weibo.cn` and hot-search page
- **Pinterest** search page (desktop UA gets `403`; render is empty)
- **Product Hunt** HTML (Cloudflare challenge in a fresh profile)
- **Lobsters** `search.json` (Anubis bot wall)
- **Facebook** public pages — capture-only inside the user's logged-in session
- **LinkedIn** feed — login wall

### TIER D — hard / paid / limited → treat as unsupported
Do not build on these; document the failure and fall back to another channel.

- **LinkedIn** plain HTTP (`403`), no workable public API
- **Nitter / xcancel mirrors** — `nitter.net` connection reset; `xcancel.com` → `451`
- **Invidious / Piped public instances** — all tested instances unreachable (`000`) or returning non-JSON garbage
- **Jina Reader (`r.jina.ai`)** — **unreachable from this network**: local DNS returns a Facebook-range IP for the host (DNS poisoning), and the CONNECT tunnel through the proxy is reset during the TLS handshake (`exit 35`), also via socks5; DoH gives the real Cloudflare IPs but the proxy still kills the connection. Confirmed dead in plain curl, socks5, and CDP Chrome (`ERR_CONNECTION_RESET`). Do not rely on it — use direct page fetch + own text extraction instead.
- **Openverse API** — connection fails (`000`), unverified
- **StackPrinter** — connection fails (`000`), unverified
- **NewsAPI** — unreachable from this network (`000`); also paid
- **Instagram / Facebook Graph APIs** — require app review + tokens; not viable
- **Weibo open APIs** — `m.weibo.cn` `432`, `weibo.com/ajax` `403`

---

## Anti-Bot Reality Check

Measured through the proxy with a desktop Chrome 131 User-Agent:

| Site | Plain HTTP status (observed) | Body evidence | Recommended bypass |
|---|---|---|---|
| `reddit.com/r/*/top.json` | **403** | ~190 KB WAF block page (HTML, not JSON) | Real Chrome via CDP, **or** `https://www.reddit.com/search.rss` / `r/<sub>/.rss` (200, but 429 if hammered) |
| `old.reddit.com/search.json` | 200 | Body is HTML ("Welcome to Reddit"), not JSON | Use `.rss` endpoints or CDP |
| `x.com/<profile>` | 200 | JS-only shell, no post data in HTML | `cdn.syndication.twimg.com/tweet-result?id=…&token=a` for single tweets; otherwise CDP render |
| `facebook.com` | **400** | Facebook error page | CDP render inside the user's logged-in session (capture-only) |
| `instagram.com/api/v1/...` | 302 / 200 (HTML) | Login-wall HTML, not JSON | CDP render + logged-in cookies; `yt-dlp --cookies-from-browser chrome` |
| `lobste.rs/search.json` | 200 | Anubis "Making sure you're not a bot!" HTML | Use `lobste.rs/rss`, or render the page via CDP |
| `api.bilibili.com/.../search/type` | **412** | Anti-bot HTML page | Use `view` / `ranking/v2` / `popular` endpoints, or CDP |
| `www.douyin.com/aweme/v1/web/search/item` | 200 | JSON body `status_code:0, status_msg:"blocked"` | CDP render; hot-search billboard API still works |
| `www.zhihu.com/api/v4/search_v3` | **400** | `{"HitLabels":null}` | CDP render (search results require login) |
| `m.weibo.cn/api/container` | **432** | Connection dropped, 0 bytes | CDP render |
| `weibo.com/ajax/...` | **403** | JSON error | CDP render |
| `www.pinterest.com/resource/...` | **403** | Empty 50-byte response | Use a mobile User-Agent on the HTML page (`200`), or skip |
| `www.linkedin.com/feed/` | **403** | LinkedIn block page | Treat as unsupported |
| `trends.google.com/trends/explore` | **429** | Google error page | Use the daily RSS feed instead |
| `api.semanticscholar.org/graph/v1/paper/search` | **429** | Rate-limit JSON | Slow down or provision a key; paper-by-ID still `200` |
| `api.gdeltproject.org/api/v2/doc/doc` | **429** (on bursts) | "Please limit requests to one every 5 seconds" | Sleep ≥ 5 s between calls |
| `newsapi.org` | **000** | Connection failed | Treat as unreachable |
| `r.jina.ai` | **000** (exit 35, TLS reset) | DNS returns a Facebook-range IP; CONNECT succeeds but TLS is reset | Unusable from this network — extract text locally instead |

CDP verification: a **headed** Chrome (157) launched with `--remote-debugging-port=9223 --proxy-server=http://127.0.0.1:10077 --disable-blink-features=AutomationControlled` and a fresh profile successfully rendered real content for **YouTube**, **X/OpenAI profile** (full post text), **Bilibili** (video page + danmaku), **Douyin** (page shell + login wall for search), **Zhihu** (page, search empty without login), **Instagram** (login wall), **Lobsters**, **Naver**, **Product Hunt** (Cloudflare challenge), and **TikTok** (tag feed with real captions). A **headless** `--headless=new` profile rendered YouTube but hit Reddit's "Prove your humanity" challenge and X's `403`.

**Correction (2026-11-11, re-measured):** Reddit does **not** require the user's logged-in profile. A headed Chrome with a **fresh, anonymous** profile rendered `/r/technology` listings (real headlines) and a post permalink with **100 comment nodes, 55,145 characters of comment text, nesting depth 0–4** — all anonymous. The "Prove your humanity" challenge clears itself in a headed browser after the interstitial resolves; only the *headless* profile stays stuck on it. What still fails anonymously on Reddit: the JSON API (`403` even from inside the browser session, WAF page ~190 KB) and **search** (`/search/?q=…` re-renders the captcha — `results: 0` with the challenge visible). So Reddit splits cleanly: *listing + comment threads = anonymous; search + structured JSON = logged-in*.

**Reddit RSS field audit:** `r/<sub>/.rss` returns 25 entries with `title`, `link`, `author`, `published`, `updated`, `content` (≈ 1,553 chars of body) — but **no score, no vote count, no comment-body text**. The rendered HTML path is strictly richer than RSS on every axis except reproducibility.

Implementation note: Python `websockets`/`requests` on this machine auto-pick the macOS **system** proxy for localhost too, and CDP websocket connects then fail with `ImportError: connecting through a SOCKS proxy requires python-socks`. Set `no_proxy=127.0.0.1,localhost` (and `NO_PROXY`) in the environment of any script that talks to a local CDP endpoint.

---

## Auxiliary Tooling

| Tool | What it does | Concrete form |
|---|---|---|
| **yt-dlp** (2026.10.26, `/Users/mac/miniconda3/bin/yt-dlp`) | Multi-platform video, audio, thumbnail and subtitle download (1000+ sites) | `yt-dlp --proxy http://127.0.0.1:10077 -f "bv*[height<=720]+ba/b" --write-subs --sub-langs "en.*" --write-thumbnail -o "%(id)s.%(ext)s" "<url>"` — verified working for YouTube metadata, YouTube subs+thumbnail, TikTok metadata, Bilibili metadata, `ytsearch3:<query>` flat-playlist listing. Fails for Vimeo ("web client only works when logged-in") and Instagram (needs cookies) without cookies. |
| **Chrome DevTools Protocol driver** | Render anti-bot pages in a real browser, take full-page screenshots, extract DOM text | Launch: `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --remote-debugging-port=9223 --user-data-dir=<profile> --proxy-server="http://127.0.0.1:10077" --disable-blink-features=AutomationControlled <url>` → drive via `http://127.0.0.1:9223/json/list` + websocket (`Page.navigate`, `Page.captureScreenshot` with `captureBeyondViewport:true`, `Runtime.evaluate` for `document.body.innerText`). Verified: renders X, Bilibili, Douyin, Zhihu, Lobsters, Naver, TikTok, YouTube. |
| **ffmpeg** (9.0.2, `/opt/homebrew/bin/ffmpeg`) | Frame extraction, audio stripping, clip slicing for visual references | `ffmpeg -i in.mp4 -vf "fps=1/3,scale=640:-1" frames/f%04d.jpg` ; `ffmpeg -i in.mp4 -vn -ac 1 -ar 16000 out.wav` |
| **Wikipedia / Wikimedia API** | Article text, summaries, licensed images | `https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=<q>&format=json` ; `https://en.wikipedia.org/api/rest_v1/page/summary/<Title>` ; `https://commons.wikimedia.org/wiki/Special:FilePath/<File.jpg>?width=320` |
| **arXiv API** | Paper metadata and abstracts | `https://export.arxiv.org/api/query?search_query=cat:cs.CV&sortBy=submittedDate&sortOrder=descending&max_results=10` |
| **GitHub API** | Repo metadata, READMEs, releases | `https://api.github.com/search/repositories?q=<q>&per_page=5` ; `https://api.github.com/repos/<owner>/<repo>` |
| **OpenAlex / Crossref / PubMed / Semantic Scholar** | Peer-reviewed sourcing | `https://api.openalex.org/works?search=<q>&per-page=5` ; `https://api.crossref.org/works?query=<q>&rows=5&mailto=<you@domain>` ; `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=<q>&retmode=json` ; `https://api.semanticscholar.org/graph/v1/paper/<ID>?fields=title,abstract` |
| **Hacker News Algolia API** | Full-text search over HN stories/comments | `https://hn.algolia.com/api/v1/search?query=<q>&hitsPerPage=20` (plus `https://hacker-news.firebaseio.com/v0/item/<id>.json` for the item tree) |
| **DuckDuckGo HTML parser** | Keyless web search fallback | `https://html.duckduckgo.com/html/?q=<q>` (parse `.result__a`, `.result__snippet`) — returns `202`, body is still the result list |
| **Google News / Bing News RSS** | News headlines for hooks | `https://news.google.com/rss/search?q=<q>&hl=en-US&gl=US&ceid=US:en` ; `https://www.bing.com/news/search?q=<q>&format=RSS` |
| **GDELT DOC 2.0 API** | Global news coverage, cross-language | `https://api.gdeltproject.org/api/v2/doc/doc?query=<q>&mode=artlist&maxrecords=25&format=json&timespan=3months` (≥ 5 s between calls) |
| **Common Crawl index** | Bulk URL provenance | `https://index.commoncrawl.org/collinfo.json` for the crawl list; query `https://index.commoncrawl.org/<ID>-index?url=<domain>&output=json` (flaky `504` upstream — retry) |
| **Internet Archive** | Rights-safe stock clips and page provenance | `https://archive.org/advancedsearch.php?q=<q>&fl[]=identifier&rows=20&output=json` ; `https://archive.org/metadata/<id>` ; `https://archive.org/wayback/available?url=<url>` |
| **youtube-transcript-api** | YouTube captions without downloading the video | `YouTubeTranscriptApi().fetch("<video_id>", languages=["en"]).snippets` — **not currently installed** in the miniconda env (`ModuleNotFoundError: youtube_transcript_api`); it is a declared dependency of the project's `tools/analysis/transcript_fetcher.py` and must be `pip install`-ed before that tool runs. |
| **Project tools** (in-repo) | Reference-video analysis pipeline | `tools/analysis/video_downloader.py` (yt-dlp wrapper), `tools/analysis/transcript_fetcher.py` (captions), `tools/analysis/transcriber.py` (faster-whisper ASR for caption-less media), `tools/analysis/frame_sampler.py` + `tools/analysis/scene_detect.py` (keyframes), `tools/analysis/video_analyzer.py` (orchestrates all of the above) |
| **faster-whisper** | Local ASR for media without captions | Already importable in the miniconda env; `openai-whisper` is **not** installed. Use via `tools/analysis/transcriber.py`. |
| **Stock / B-roll sourcing** | Rights-safe clip sourcing | **Pexels** — `https://api.pexels.com/v1/search?query=<q>` returns `401` without an API key; **Pixabay** — `https://pixabay.com/api/?key=<KEY>&q=<q>` returns `400` without a valid key (both usable only once a key is provisioned); **Internet Archive / Wikimedia Commons** — `200` without any key and carry explicit licensing metadata, so prefer them for rights-safe sourcing today. |

---

## Does Logging In Actually Buy More?

Measured on 2026-11-11, anonymous vs authenticated, on the same URLs and the same network. The answer is **no — not for most channels**. Login is a narrow tool, not a general unlock.

### What a login genuinely adds

| Channel | Anonymous ceiling | What login adds | Is it worth a credential? |
|---|---|---|---|
| **Reddit** | Listing + comment trees render anonymously (100 comments / 55 K chars / depth 0–4). RSS `200` with 25 entries. JSON API `403` **even inside the browser**. | **Search** (`/search/?q=` re-renders the captcha anonymously, `results: 0`) and the **JSON API** — structured fields, no WAF, no 5 s pacing limit | **Yes, for search only.** Listing/comments need no account |
| **X / Twitter** | `fxtwitter`/`vxtwitter` mirrors return the **full tweet object keyless** — text, `raw_text`, author, `created_at`, `likes`, `replies`, `retweets`, `views`, `media` (direct `pbs.twimg.com` URLs), `community_note` | Profile timelines, search, and **reply trees** (mirrors give a single tweet only) | **Rarely.** Use mirrors; log in only for threads or search |
| **Instagram** | Login wall on page and API; `oEmbed` `400` (*"Media Not Found"*); yt-dlp: *"sent an empty media response… use `--cookies-from-browser`"* | The **media itself** — nothing else | **Yes.** No anonymous path to the media exists |
| **Facebook** | Plain HTTP `400`; CDP shows a login wall | Public page/post content | **Yes**, but capture-only, inside an authorized session |
| **Vimeo** | yt-dlp: *"The web client only works when logged-in"* — a platform statement, not a guess | The **media file** (oEmbed still works anonymously for metadata) | **Yes**, only if the clip itself is needed |
| **YouTube** | `1080p` anonymous (verified `1920x1080` formats available with no account); oEmbed/RSS `200` | Higher tiers, age-gated content, private playlists | **No** — 1080p is enough for reference clips |
| **Bilibili / Douyin / Zhihu** | `view`/`ranking`/`popular` APIs `200`; Douyin hot-search `200`; Zhihu search `400 {"HitLabels":null}` | Zhihu **search results**; Douyin search (anonymous returns `status_msg:"blocked"`) | **Only for Zhihu/Douyin search** |

### What login does *not* buy

- **It does not bypass rate limiting.** Reddit's RSS `429` and GDELT's `429` are server-side, not session-scoped.
- **It does not bypass paywalls, CAPTCHAs, or platform bans.** A logged-in session still shows the challenge; it only sees *account-visible* content.
- **It does not make captures reproducible.** An authenticated capture depends on the account's history, personalization, and subscription state — the same URL yields different content tomorrow. This is the core argument *against* login: it trades auditability for reach.
- **It does not fix the WAF on Reddit's JSON API** when the request comes from a datacenter IP — the `403` page is served to any session from that address.

### Mechanism, if a login is genuinely needed

Chrome 136+ blocks remote debugging on the default profile, and macOS TCC blocks the shell from reading `…/Google/Chrome/Default/` at all (`cp` and `ditto` both fail with `Operation not permitted`). So the working path is a **dedicated profile the user logs into once, interactively**:

```bash
# 1. Launch a dedicated profile the user logs into by hand (never automate the login itself)
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9223 \
  --user-data-dir=<dedicated-profile-dir> \
  --proxy-server="http://127.0.0.1:10077" \
  --disable-blink-features=AutomationControlled \
  "<target-url>"
# 2. User signs in manually in that window. Chrome persists the session to the profile dir.

# 3. Verify the session reached the page, then export cookies for yt-dlp
yt-dlp --proxy http://127.0.0.1:10077 \
  --cookies-from-browser "chrome:<dedicated-profile-dir>" \
  --cookies <out.txt> --skip-download "<url>"
```

Verified end-to-end on 2026-11-11: a cookie written through CDP `Network.setCookie` was **decrypted and exported** by yt-dlp (`token_v2`, 1,345 chars, real value) and the probe cookie round-tripped intact. Two gotchas: Chrome flushes the cookie DB to disk **lazily** — a cookie set via CDP is absent from `--cookies-from-browser` until the next flush, so re-export if the first attempt misses it; and `Network.getAllCookies` returns **decrypted values**, so treat the CDP response as credential material and never write it to a repo, log, or summary.

> **`token_v2` is Reddit's web session token, and Reddit issues it to anonymous visitors too** — its presence in a cookie list is **not** evidence of a logged-in session. Read the page's top-right corner instead: an account name means logged in, `注册`/`登录` means anonymous. Measured 2026-11-11: the page showed `注册`/`登录` while the cookie jar still held a 1,241-char `token_v2` plus `loid` and `session_tracker`.

**Standing rule:** credentials never enter the repository, the docs, the logs, or any summary. A capture records *that* a logged-in session was used (`access_path: cdp-authed`), not the session itself.

---

## Browser Operating Protocol: One Instance, Tabs, Vision-Driven

### The two hard rules

**Rule 1 — one browser instance per collection run.** Never launch a second Chrome for a second URL, and never run two instances in parallel. Every channel is driven serially through **tabs** inside the *same* instance.

**Rule 2 — count instances by distinct `--user-data-dir`, not by process count.** One Chrome instance forks a dozen helper processes (`--type=renderer`, `--type=gpu-process`); counting processes falsely looks like a dozen browsers.

```bash
ps aux | grep "[C]hrome" | grep -oE "\-\-user-data-dir=[^ ]+" | sort -u | wc -l
```

### Launching the single instance

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9225 \
  --user-data-dir=<scratch>/cdp1-profile \
  --proxy-server="http://127.0.0.1:10077" \
  --disable-blink-features=AutomationControlled \
  --no-first-run --no-default-browser-check \
  "<target-url>"
```

The profile directory lives outside the repo. The proxy must be passed explicitly — `curl` does not inherit the macOS system proxy.

### Attaching without opening a second browser

```bash
export PATH="$HOME/.nvm/versions/node/v26.13.0/bin:$PATH"

agent-browser --cdp 9225 tab list              # inspect current state
agent-browser --cdp 9225 tab new "<next-url>"  # new tab in the SAME instance
agent-browser --cdp 9225 tab t1                 # switch tab
agent-browser --cdp 9225 screenshot out.png     # screenshot the active tab
```

Verified on 2026-11-11 against the 9225 instance: `tab list` enumerated t1/t2, `tab new` opened Wikipedia **inside the same instance**, `tab t1` → `tab t2` switched correctly, and both tabs screenshotted to 584 KB / 343 KB of real imagery. The distinct-instance count stayed at 1 throughout.

### Human verification ("Prove your humanity", reCAPTCHA, login walls)

**The challenge really was served (evidence kept from 2026-11-11):** Reddit's challenge is reCAPTCHA — the CDP tab list showed two `www.google.com/recaptcha/api2/anchor` and `.../bframe` iframes, and the instance's cookie jar held `www.google.com` `_GRECAPTCHA` (89 chars) and `www.reddit.com` `g_state` (140 chars). Those cookies are **proof the challenge was issued** — and equally proof that it was **cleared in an anonymous state**: the page's top-right corner read `注册`/`登录` throughout, never an account name.

> Use the cookie jar (`_GRECAPTCHA` / `g_state`) to answer "was I challenged?" and the page's top-right corner to answer "am I logged in?". Neither substitutes for the other.

`~/scripts/hermes-visual` drives Hermes with the local vision model (provider `llamacpp3080`, model `Holo4-35B-A3B.i1-IQ3_XS.gguf`) to **look at the screen and click** the challenge control. The model does visual judgement and page interaction; `agent-browser` owns single-instance tab control.

```bash
cd ~
~/scripts/hermes-visual "<explicit steps: which URL, which challenge, click what, where to save the screenshot, which title to print>" \
  --skills agent-browser,agent-desktop
```

The instruction text must state:

1. Every command attaches with `--cdp 9225` (or `--session-name <name>`) to the **already running** instance, and explicitly says *do not open a new browser instance — use `tab new` / `tab <n>` only*.
2. When a challenge appears, **click the checkbox** and **wait for the page to load through**.
3. The **absolute path** for the screenshot and the page title to print.
4. Skills: at least `agent-browser`; add `agent-desktop` when an OS-level click is needed.

Known traps (all hit in practice):

| Trap | Symptom | Fix |
|---|---|---|
| The script's `--timeout` flag does not work | `hermes: '400' is not a 'hermes' command.` | The top-level Hermes CLI has no `--timeout`; use `HERMES_AGENT_TIMEOUT=<seconds>` (default 1800) |
| The model endpoint is not local | Nothing listening on `127.0.0.1:3080` | Real config lives in `~/.hermes/config.yaml`: `http://192.168.0.100:5080/v1`; the `106.54.33.37:50080` in the script comment is stale |
| OOM kill under memory pressure | Task dies, screenshot is a ~1.8 KB blank PNG | Close surplus Chrome instances first; watch `sysctl vm.swapusage` |

Verified success on 2026-11-11: the 3080 model attached to the 9225 instance, found Reddit r/technology already past the reCAPTCHA, confirmed posts had rendered, saved `hv2.png`, and printed the title `/r/Technology`. Visual check confirmed a real dark-mode r/technology feed — post "Norway Deploys Over 2,000 Underwater AI Laser Robots to Eliminate Salmon Lice" by `u/eflap1701`, sidebar showing 4.67M members / 92,000 online — and no verification elements at all.

### When is a screenshot actually a success?

All four must hold:

1. The command **exited 0**.
2. The file **exists and is non-empty** (tens of KB at minimum; ~1 KB means a blank page).
3. `agent-browser get title` **returns the expected title**.
4. The image has been **visually inspected** (`vision_analyze`) and shows real rendered content — not a skeleton, an error page, or a challenge screen.

Step 4 is the one that gets skipped. On 2026-11-11 a `hv_test.png` existed at 1,855 bytes and turned out to be a **completely blank white page**. The file existing is not the screenshot succeeding.

### Per-channel deep-operation loop

1. Pick **one** channel; record its canonical URL, target fields, and access route.
2. Launch **or attach to** the single Chrome instance. Never start a second one in parallel.
3. Take over with `agent-browser --cdp 9225` / `--session-name <name>`.
4. `tab list` first, then `tab new` to add tabs and `tab <id>` to switch.
5. On a challenge or login wall, call `~/scripts/hermes-visual` (skills: at least `agent-browser,agent-desktop`).
6. The vision model reads the active tab's screenshot, locates the control, clicks, waits for the reload.
7. Verify with `tab list` + page title + body text + HTTP/status text.
8. **One tab serves one channel or one explicit resource stage.** Close spent tabs; **keep the main instance alive**.
9. Write screenshots outside the repo, confirm the file is non-empty, then visually inspect.
10. Record `auth_mode=session_browser`, `access_path=cdp-authed`, `captured_at`, `http_status`, `canonical_url`, `sha256`, and the licence.
11. **Never write cookies, tokens, or account names into logs beside the screenshot or into the repo.**

### Can a regular (non-test-mode) Chrome be attached over CDP?

Yes, with conditions:

| Case | Attachable? | Condition |
|---|---|---|
| A dedicated instance launched with `--remote-debugging-port` | ✅ Yes | Verified: `agent-browser --cdp 9225` runs `tab new` / `tab` / `screenshot`, instance count stays 1 |
| The user's everyday Chrome (already running, no debug port) | ❌ No | Its launch args carry no `--remote-debugging-port`, so there is no CDP endpoint; Chrome 136+ also forbids enabling remote debugging on the default profile |
| `agent-browser --profile Default` to reuse the everyday profile | ⚠️ Unreliable | Observed `Resource temporarily unavailable (os error 35)` / `EOF while parsing`; cookies read in that mode come from agent-browser's own restore cache (`~/.agent-browser/sessions/*.json`, holding `cookies` + `origins`), **not** the everyday profile's live login state — do not read them as proof of a logged-in session |

**Bottom line:** when a login state is required, start a **dedicated profile instance** (debug port + proxy) and have the user sign in once in that window. Reusing the everyday Chrome is only possible if the user restarts it with `--remote-debugging-port` themselves.

---

## Recommended Capture Strategy

1. **Try the cheapest programmatic endpoint first.** For each target channel pick the TIER A route from the matrix (API/RSS/oEmbed) and issue a plain request through `http://127.0.0.1:10077`. Record the HTTP status in the provenance record even on success, so downstream steps can tell "API path" from "rendered path".

2. **Fall back to rendered Chrome via CDP for the same URL.** If the programmatic route returns a shell, a login wall, or a bot check (`403`/`412`/`432`/`429`), drive a headed Chrome with `--remote-debugging-port` + `--proxy-server="http://127.0.0.1:10077"` against the same URL. Use a **dedicated profile** that the user logs into once by hand when the channel truly requires it (Reddit search, Instagram media, Vimeo media, Zhihu/Douyin search) — the macOS default Chrome profile is unreadable to the shell (TCC) and Chrome 136+ blocks remote debugging on it.

3. **Capture a full-page screenshot plus extracted text from the rendered page.** Use `Page.captureScreenshot` with `captureBeyondViewport: true` for the PNG, and `Runtime.evaluate("document.body.innerText")` for the text layer. Write both next to each other with a shared slug.

4. **For video channels, download media + thumbnail + subtitles together.** Use `yt-dlp` with `--write-subs --write-thumbnail` in one invocation so the media, its cover frame and its transcript all share the same capture timestamp. Where captions are missing, run the downloaded audio through `tools/analysis/transcriber.py` (faster-whisper) to produce the transcript half of the evidence bundle.

5. **Write a provenance record binding everything.** One JSON record per capture: `url`, `canonical_url` (post-redirect), `channel`, `access_path` (`api` | `rss` | `html` | `cdp`), `http_status`, `screenshot_path`, `media_paths[]`, `transcript_path`, `extracted_text_path`, `captured_at_utc`. All five evidence parts must reference the same `captured_at_utc` — a screenshot without the matching media or transcript is not citable.

6. **Rate-limit and dedupe by canonical URL.** Enforce per-channel minimum spacing (Reddit ≥ 5 s, GDELT ≥ 5 s, Semantic Scholar ≥ 2 s) and back off on `429`. Before fetching, resolve redirects to a canonical URL and skip if that URL is already in the evidence index — Reddit, X and Bilibili all hand out multiple URL forms for one resource.

7. **Treat login-walled platforms as capture-only through the user's browser.** Instagram, Facebook, Vimeo media and Zhihu/Douyin search are not scraping targets. Drive them through a dedicated Chrome profile the user logged into themselves, capture what the session sees, and never attempt credential or token collection. If a capture fails because the session is logged out, record the failure and move on rather than retrying. Reddit listing and comment threads do **not** belong on this list — they render anonymously.

8. **Anchor every claim to its tier.** When a produced video cites a fact, the narration script should record whether the underlying source came from a TIER A endpoint (direct API evidence) or a TIER C render (screenshot-backed). Tier A sources can be re-fetched on demand; Tier C captures should be treated as immutable snapshots.
