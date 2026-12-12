# Look-ahead bias in a news backtest

Could a bot using AlphAI have seen this NVDA article by 21:00 UTC on December 11?

| Article `240a15a01330ea33` | UTC |
| --- | ---: |
| Publication time in the feed | 20:46:18 |
| Bot makes a decision | 21:00:00 |
| AlphAI receives the article | 21:04:39 |

A backtest that filters only by publication time would include it more than four
minutes early. **64 of 156 articles** in this five-day sample cross the daily
cutoff. [Try the same data in your browser](https://alphai.io/?utm_source=github&utm_medium=referral&utm_campaign=news_backtest#news-backtest).

## Run it offline

Python 3.10+ is enough. The [script](backtest.py) reads the [CSV](nvda-amd-news-2026-12-07.csv)
beside it. You can save just those two files or clone the repository.

```bash
git clone --depth 1 https://github.com/makeev/alphai-sdk.git
cd alphai-sdk/examples/news_backtest
python3 backtest.py
```

```text
NVDA + AMD | 19:00 to before 21:00 UTC
Date        Published   Before   At or after
2026-12-07         38       26            12
2026-12-08         41       25            16
2026-12-09         15        7             8
2026-12-10         43       23            20
2026-12-11         19       11             8
Total             156       92            64
64 of 156 articles arrived at or after the cutoff (41.0%).
```

Move the decision to 20:30, narrow it to AMD, or inspect the excluded rows.

```bash
python3 backtest.py --cutoff 20:30
python3 backtest.py --cutoff 20:30 --ticker AMD
python3 backtest.py --cutoff 20:30 --ticker AMD --excluded > late.csv
```

The AMD run excludes 3 of 12 articles. Look for `83dd96b4e3ee9399` in
`late.csv`. It was published at 20:21 UTC on December 10 and arrived at 06:37
**the next day**. Comparing clock times alone would let it through.

## How to read the counts

1. Select articles with `time_published` from 19:00 UTC up to, but excluding,
   the cutoff on each day. Choose any five-minute step from 19:15 to 21:00.
   The feed can use discovery time when the publisher's timestamp is unreliable.
2. Count each `uid` once. Nine articles match both tickers. They appear in each
   individual run and count once in the combined run.
3. Exclude articles with `created_at >= cutoff_utc`. AlphAI records
   `created_at` on receipt. Enrichment, delivery and your polling interval
   can delay the first time your code sees an article.

The 92 earlier receipts are an **upper bound** on what a client could have seen.
The CSV freezes a December 12, 2026 snapshot of December 7–11 articles tagged
NVDA or AMD with relevance of at least 4. Each article keeps its own UID even
when several publishers cover one story. Later arrivals can change a fresh
query. This NVDA-heavy sample is too narrow to estimate feed-wide latency.

## Optional live example

To record what your bot actually saw, install `alphai-sdk` and set
[`ALPHAI_API_KEY`](https://github.com/makeev/alphai-sdk#authentication).
This makes one request and saves the first response for each UID in memory.

```python
from datetime import datetime, timezone

from alphai import Client

first_seen = {}
cursor = None
with Client() as client:
    page = client.news.list(sort="ingested", symbol="NVDA", cursor=cursor)
    received_at = datetime.now(timezone.utc)
    for article in page.results:
        uid = article.original.uid
        if uid not in first_seen:
            first_seen[uid] = (received_at, article.model_dump_json())

print(f"Recorded {len(first_seen)} articles")
```

For [repeated polls](https://github.com/makeev/alphai-sdk#poll-for-what-is-new-sortingested),
persist new entries before saving `page.next_cursor`. Reload both the saved
entries and that cursor on your next poll. For a decision at time `t`, replay
only payloads with `received_at < t`. This preserves the scores your bot first
saw, even if a later request returns a revision.
