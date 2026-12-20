---
name: private-search
description: Use the user's private SearXNG instance for web search. The instance runs on the user's NAS, so it answers only from the home network. Use when you need to look something up on the internet, verify a fact, find documentation, or research a topic, and fall back to the tool's own web search when the instance does not answer.
---

# Private Search

The user runs a private SearXNG instance on the NAS. It is meant for LLM use and
can be used any time instead of other web search tools while you are on the home
network.

## Endpoint

```
http://10.31.1.9:30053/search?q=<query>&format=json
```

## How to query

Fetch the JSON endpoint with the tool's web-fetch tool — `webfetch` in opencode,
`WebFetch` in Claude Code, the built-in web fetch in Codex — or `curl` via bash.
URL-encode the query.

```
http://10.31.1.9:30053/search?q=GLM-5.3+model+capabilities&format=json
```

## Response shape

The JSON response has these top-level keys:

- `results` — array of search hits. Each hit has `title`, `content` (snippet),
  `url`, and `engine`.
- `answers` — direct answers, when available.
- `infoboxes` — structured knowledge boxes, when available.
- `suggestions` — related query suggestions.
- `corrections` — spelling corrections.
- `unresponsive_engines` — engines that failed; ignore.

## Usage notes

- Prefer `format=json` so the output is machine-readable.
- If a result's `url` looks authoritative (official docs, source repo), follow
  it with the same fetch tool to read the full page rather than relying on the
  snippet.
- Some engines behind SearXNG may be rate-limited or CAPTCHA-gated; if a query
  returns few results, rephrase or retry.
- The instance is on the NAS. If the request does not answer at all, say the
  service is unreachable and use the tool's own web search instead; never report
  an empty result set as if the instance had answered.
