# OneFeedAPI Brand Monitor

A self-hosted agent for tracking public brand mentions across Xiaohongshu (RedNote), Douyin and Bilibili. Give it a brand and a spending limit once. It checks for new posts every UTC day, prioritizes possible product issues and delivers a local HTML brief with source references. No hosted language model or email service is needed.

[中文上手指南](README.zh.md) · [Example report](example.md) · [API documentation](https://onefeedapi.com/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent)

## Run a simulation first

Python 3.9+ with SQLite. No dependencies or keys. Run from this directory.

```sh
python3 -m unittest -v
python3 monitor.py
```

Open the printed HTML file. The fictional MossCup sample includes a leaking lid on two platforms. You can inspect both posts before escalating. Demo and live histories are separate.

## Monitor a brand

Live searches cost money. Set ONEFEEDAPI_KEY in a secret manager or enter it privately in Bash.

```bash
read -rs -p 'OneFeedAPI key ' ONEFEEDAPI_KEY
export ONEFEEDAPI_KEY
python3 monitor.py --live --brand 'Your Brand' --max-price 0.02 --daily
```

Leave the process running. It checks immediately and once per UTC day thereafter. Stop with Ctrl+C. Omit --daily for one pass from a scheduler. Use one process and keep the same persistent --out folder. A daily run can start just before midnight and the next one just after.

The example permits at most three searches per brand per UTC date at $0.02 each, or **$0.06 per day**. This is a ceiling, not a quote. A lower limit can refuse a search. Each request carries X-Max-Price and a source-specific daily idempotency key. SQLite reserves the attempt before sending it. Failures, including interruptions, are not retried that day. Deleting state, running extra copies or changing brands can increase total spend.

## Inspect the evidence

- The agent reads one latest search page from each of [Xiaohongshu](https://onefeedapi.com/apis/xiaohongshu/notes/search/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent), [Douyin](https://onefeedapi.com/apis/douyin/videos/search/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent) and [Bilibili](https://onefeedapi.com/apis/bilibili/videos/search/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent) via the OneFeedAPI REST API. It uses no social account credentials. Only use data you have permission to process.
- It matches normalized brand text and remembers source IDs. Newly seen means new to this monitor, not necessarily newly published. Counts describe a sample, not platform-wide reach.
- A small local multinomial naive Bayes classifier learns from the bilingual seed examples in monitor.py. It groups intent and abstains on weak evidence. A potential issue takes priority over other signals. Otherwise the most frequent label guides the suggested action. Reports use deterministic prose. Sarcasm, negation, short posts and ambiguous names can mislead this model. Verify before acting.
- Read reports/live/&lt;brand hash&gt;/latest.html or the dated archive. Failed sources are marked unavailable. Reports and SQLite store excerpts and URLs in plain text. Keep the folder private and remove it when no longer needed. No posts, emails or messages are sent.

## Download and license status

[Download ZIP](https://github.com/onefeedapi/brand-monitor-agent/archive/refs/heads/main.zip) and extract it, or clone this repository. Open a terminal in the directory containing monitor.py. Use Python 3.9+ with SQLite and a writable, persistent directory. No pip packages, GPU or cloud model are required. Only live mode needs network access, a OneFeedAPI key and sufficient credit.

Copyright OneFeedAPI. The source is public for inspection. No open-source license is granted. Obtain permission before redistributing the code or incorporating it into another product. [API terms](https://onefeedapi.com/terms/) apply separately to live searches.

## What a daily check costs

One brand, one latest-results page per platform. Prices in USD per successful request, checked 2026-12-29.

| Search | Standard | Higher-priced alternative |
| --- | ---: | ---: |
| [Xiaohongshu notes](https://onefeedapi.com/apis/xiaohongshu/notes/search/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent) | $0.020 | $0.080 |
| [Douyin videos](https://onefeedapi.com/apis/douyin/videos/search/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent) | $0.020 | $0.044 |
| [Bilibili videos](https://onefeedapi.com/apis/bilibili/videos/search/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent) | $0.002 | — |

Three successful standard searches total **$0.042**. At the same rates, 30 daily checks cost **$1.26**. A failed API call is free. A successful page may contain no new matching posts after filtering. Classification and report generation run locally without extra API charges.

The example cap of $0.02 per request excludes both higher-priced alternatives. Three attempts give a theoretical ceiling of $0.06 per UTC day ($1.80 over 30 UTC days). This assumes one brand, one process and retained state. There is no account-wide or monthly spending control in the script. [Current rates](https://onefeedapi.com/pricing/?utm_source=github&utm_medium=referral&utm_campaign=brand-monitor-agent) apply. Live API use is prepaid with no subscription. New email signups receive $0.10 trial credit and top-ups start at $1.

## Data access and permitted use

OneFeedAPI is an independent service. Its backend queries external public-data search interfaces and normalizes the results. These are not presented as official platform APIs or as evidence of platform endorsement. The monitor searches public notes on Xiaohongshu and public video listings on Douyin and Bilibili. It does not request private messages, platform passwords or cookies.

Check each platform's current terms and your permissions before running. For Xiaohongshu, keep note excerpts private and verify the original before quoting. For Douyin, review the linked post without downloading the video. For Bilibili, retain the source link and check creator rights before reuse. Public visibility alone does not grant republication rights. Do not bypass access controls or collect private data. If you lack permission for any source, use the offline demo instead.

## FAQ

**Can I monitor Chinese and English names?** Yes. The matcher normalizes case and character width. It does not translate aliases. Separate brand names can generate separate charges.

**How does it decide what needs attention?** A local naive Bayes classifier uses English words and Chinese character pairs. It flags potential issues ahead of buying questions, requests and praise. Weak signals go to Other. Check the source before escalating.

**What leaves my machine?** Live searches send the brand query and request metadata to OneFeedAPI over HTTPS. The API key authenticates the request. No report is uploaded. Opening a source link visits that site.

**What stays on disk?** SQLite and HTML files under the output folder contain plain-text excerpts (up to 240 characters), identifiers, labels and links. Restrict access. Deleting the history resets local deduplication and attempt tracking.

**Can I add a fourth platform?** There is no runtime switch. A new integration would need a search endpoint, field mapping, tests and a revised budget. Check licensing and data rights first.

**Does a missing source mean nobody mentioned us?** No. An unavailable source is a coverage gap. Even a successful search samples only the first page.
