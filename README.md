# OneFeedAPI Brand Monitor

A self-hosted agent for tracking public brand mentions across Xiaohongshu (RedNote), Douyin and Bilibili. Give it a brand and a spending limit once. It checks for new posts every UTC day, prioritizes possible product issues and delivers a local HTML brief with source references. No hosted language model or email service is needed.

[中文上手指南](README.zh.md) · [Example report](example.md) · [API documentation](https://onefeedapi.com/)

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

- The agent reads one latest search page from each of [Xiaohongshu](https://onefeedapi.com/apis/xiaohongshu/notes/search/), [Douyin](https://onefeedapi.com/apis/douyin/videos/search/) and [Bilibili](https://onefeedapi.com/apis/bilibili/videos/search/) via the OneFeedAPI REST API. It uses no social account credentials. Only use data you have permission to process.
- It matches normalized brand text and remembers source IDs. Newly seen means new to this monitor, not necessarily newly published. Counts describe a sample, not platform-wide reach.
- A small local multinomial naive Bayes classifier learns from the bilingual seed examples in monitor.py. It groups intent and abstains on weak evidence. A potential issue takes priority over other signals. Otherwise the most frequent label guides the suggested action. Reports use deterministic prose. Sarcasm, negation, short posts and ambiguous names can mislead this model. Verify before acting.
- Read reports/live/&lt;brand hash&gt;/latest.html or the dated archive. Failed sources are marked unavailable. Reports and SQLite store excerpts and URLs in plain text. Keep the folder private and remove it when no longer needed. No posts, emails or messages are sent.
