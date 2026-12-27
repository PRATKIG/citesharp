<p align="center"><img src="assets/logo.svg" width="88" alt="Citesharp logo"></p>
<h1 align="center">Citesharp</h1>
<p align="center"><b>Scores a page for AI search readiness</b></p>
<p align="center">
  <a href="https://github.com/PRATKIG/citesharp/actions/workflows/tests.yml"><img src="https://github.com/PRATKIG/citesharp/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
</p>

**Citesharp is a free, open-source GEO (generative engine optimization) audit tool.** Give it a URL and it checks whether AI search engines such as ChatGPT search, Perplexity and Google can reach the page, read it, find evidence in it and tell who wrote it. You get a score out of 100 and the fixes worth the most points.

## Quick answers

| Question | Answer |
|---|---|
| **What is Citesharp?** | A free command-line tool that scores a page for AI search readiness |
| **Who is it for?** | SEO and content teams, developers who want a page check in CI, and anyone asking why AI answers skip their site |
| **What do I give it?** | A URL or an HTML file |
| **What do I get?** | A score out of 100, the reason for every point, and a ranked list of fixes |
| **What does it need?** | Python 3.10 or newer, nothing else |
| **Does it cost anything?** | No. It is open source under the MIT license, with no API key or account |

**Jump to:** [Why it exists](#why-it-exists) · [Install](#install) · [Examples](#examples) · [How it works](#how-it-works) · [Limits](#limits) · [FAQ](#faq)

## Why it exists

People now ask ChatGPT, Perplexity and Google's AI for answers they used to find by clicking links. Those engines can only quote a page they can reach, read and trust. Many good pages fail on something small: a crawler blocked in robots.txt, text that only appears after JavaScript runs, no named author, or no date.

Citesharp finds those problems in a few seconds. Every point it takes off comes with the reason, so you can see exactly what to change. The same page always gets the same score on the same day, which makes it easy to compare before and after.

## Install

```bash
pip install git+https://github.com/PRATKIG/citesharp
```

It needs Python 3.10 or newer and nothing else.

## Try it

With [uv](https://docs.astral.sh/uv/) you can run it without installing anything:

```bash
uvx --from git+https://github.com/PRATKIG/citesharp citesharp https://example.com
```

Or, once installed:

```bash
citesharp https://example.com
citesharp https://example.com --json
citesharp draft.html --min-score 70     # exits with 1 below 70, for CI
```

## Examples

### See a full report

The same topic, written two ways. Both files are in `examples/`.

```text
$ citesharp examples/before.html --top 3

examples/before.html
Score 24/100 (poor)

Access  11.4/15
  + Indexable                          10/10  no noindex
  ~ Text present without JavaScript   1.4/5   29 words in the HTML

Structure  5.2/25
  ~ Title                             2.5/5   4 characters
  - Meta description                    0/4   0 characters
  - Single H1                           0/5   0 found
  ~ Heading order                     2.7/4   1 skipped
  - Lists or tables                     0/3   0 found
  - Language and canonical              0/4   neither set

Evidence  2.7/25
  ~ Answer near the top               2.4/6   first real paragraph: 10 words
  - Specific numbers                    0/6   0 in the prose
  - Links to sources                    0/7   0 other sites linked
  ~ Depth                             0.3/6   29 words

Identity  0/17
  - Valid structured data               0/7   none
  - Named author or organisation        0/5   none
  - Date                                0/5   no machine-readable date

Fix first
  1. Link to the original source of important claims. (+7)
  2. Add JSON-LD that matches what the page shows. (+7)
  3. Back claims with figures, dates or measurements. (+6)
```

```text
$ citesharp examples/after.html --top 3

examples/after.html
Score 88/100 (strong)

Access  13.9/15
  + Indexable                          10/10  no noindex
  ~ Text present without JavaScript   3.9/5   78 words in the HTML

Structure  25/25
  + Title                               5/5   42 characters
  + Meta description                    4/4   111 characters
  + Single H1                           5/5   1 found
  + Heading order                       4/4   0 skipped
  + Lists or tables                     3/3   1 found
  + Language and canonical              4/4   lang and canonical

Evidence  16.3/25
  + Answer near the top                 6/6   first real paragraph: 31 words
  ~ Specific numbers                  4.8/6   4 in the prose
  ~ Links to sources                  4.7/7   2 other sites linked
  ~ Depth                             0.8/6   78 words

Identity  17/17
  + Valid structured data               7/7   Article, Person
  + Named author or organisation        5/5   author named
  + Date                                5/5   updated 26 days ago

Fix first
  1. Cover the topic fully; very short pages leave little to quote. (+5.2)
  2. Link to the original source of important claims. (+2.3)
  3. Back claims with figures, dates or measurements. (+1.2)
```

### Check a live website

The documentation page for Python's `csv` module, checked on 27 December 2026:

```text
$ citesharp https://docs.python.org/3/library/csv.html --top 3

https://docs.python.org/3/library/csv.html
Score 74/100 (good)

Access  30/30
  + AI search crawlers allowed         15/15  all allowed
  + Indexable                          10/10  no noindex
  + Text present without JavaScript     5/5   3943 words in the HTML

Structure  23/25
  + Title                               5/5   64 characters
  ~ Meta description                    2/4   200 characters
  + Single H1                           5/5   1 found
  + Heading order                       4/4   0 skipped
  + Lists or tables                     3/3   10 found
  + Language and canonical              4/4   lang and canonical

Evidence  21.4/25
  ~ Answer near the top               2.4/6   first real paragraph: 115 words
  + Specific numbers                    6/6   15 in the prose
  + Links to sources                    7/7   5 other sites linked
  + Depth                               6/6   3943 words

Identity  0/20
  - Valid structured data               0/7   none
  - Named author or organisation        0/5   none
  - Date                                0/5   no machine-readable date
  - llms.txt                            0/3   missing

Fix first
  1. Add JSON-LD that matches what the page shows. (+7)
  2. Name the author, on the page and in JSON-LD. (+5)
  3. Show a published or updated date and add dateModified. (+5)
```

### Stop a weak page from going live

With `--min-score`, the command fails when a page scores too low, so a CI job can catch it:

```text
$ citesharp examples/before.html --min-score 70 > /dev/null; echo "exit code $?"

exit code 1
```

## How it works

| Area | Points | Checks |
|---|---|---|
| Access | 30 | AI search crawlers allowed, indexable, text present without JavaScript |
| Structure | 25 | Title, description, single H1, heading order, lists or tables, language and canonical |
| Evidence | 25 | Answer near the top, specific numbers, links to sources, depth |
| Identity | 20 | Valid JSON-LD, named author, date, llms.txt |

Decisions behind the rubric:

- **Training bots and search bots are different.** Blocking GPTBot costs nothing here. Blocking OAI-SearchBot does, because that crawler feeds ChatGPT search.
- **robots.txt follows RFC 9309**, including wildcards and longest-match rules.
- **A blocked page is capped at 40**, however good its markup is.
- **Unknown is not zero.** Checks that need a live site are left out when you score a local file.
- **llms.txt is worth 3 points**, because evidence that crawlers rely on it is thin.

Each check is one small function in `checks.py`, so adding or reweighting one is a few lines.

## Limits

- This measures readiness. It does not predict citations. A [published study](https://github.com/Auriti-Labs/geo-optimizer-skill/tree/main/research/calibration-2026-10) of a similar score found no link with Perplexity citations.
- The weights are my judgement, not fitted to data.
- It does not run JavaScript, and it cannot see firewall rules that block crawlers by IP.

## FAQ

### How do I check if my website is ready for AI search?

Run `citesharp https://your-site.com`. It reads the page, robots.txt and llms.txt, runs 17 checks and lists the fixes in order of points.

### Does blocking GPTBot remove my site from ChatGPT search?

No. OpenAI uses GPTBot for training and OAI-SearchBot for ChatGPT search, and you can allow one and block the other. Citesharp only takes points off when search crawlers are blocked.

### Does a high score mean AI will cite my page?

No. It means nothing obvious is in the way. Whether a page is cited also depends on the question, the competition and the engine.

### What is GEO (generative engine optimization)?

Making content easy for AI answer engines to find, understand and quote. It overlaps with SEO, and also covers things like AI crawler access and clear, quotable statements.

### What is a good score?

85 or more is strong, 65 to 84 is good, 40 to 64 is weak and below 40 is poor. A page that search crawlers cannot index is capped at 40.

### What should I fix first?

Follow the "Fix first" list, which is sorted by points. In general: crawler access, then indexing, then evidence and authorship.

### Do I need an API key?

No. Citesharp uses fixed rules, not an AI model, so it costs nothing to run.

### Can I check several pages at once?

Yes. List them: `citesharp https://a.com https://a.com/pricing`.

## Related work

[geo-optimizer-skill](https://github.com/Auriti-Labs/geo-optimizer-skill) covers many more checks. Citesharp is an independent, smaller implementation.

## More free tools

- [Botledger](https://github.com/PRATKIG/botledger) finds AI crawlers in server logs
- [Docsweft](https://github.com/PRATKIG/docsweft) generates and checks llms.txt
- [Mentionmesh](https://github.com/PRATKIG/mentionmesh) tracks brand mentions in AI answers

Found a bug or missing something? [Open an issue](https://github.com/PRATKIG/citesharp/issues).

## Development

```bash
git clone https://github.com/PRATKIG/citesharp && cd citesharp
pip install -e .
python -m unittest discover -s tests
```

## License

MIT

## About the author

Hi, I'm Prateek. I founded [SettleBuddy](https://settlebuddy.io), one AI app for your whole move to a new country. It covers visas, housing, learning the language and settling in.

Made by **Prateek Singh** ([Instagram](https://www.instagram.com/yours_trulyprateek/)), founder of **SettleBuddy** ([settlebuddy.io](https://settlebuddy.io))
