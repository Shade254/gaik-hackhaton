# EU call screener for CLIC Innovation

Finds open, upcoming and recently closed EU funding calls and ranks them by relevance to
CLIC Innovation's three themes: energy systems, circular economy and bioeconomy.
Built with the [GAIK toolkit](https://github.com/GAIK-project/gaik-toolkit).

## Run it

```bash
cp .env.example .env        # add an OpenAI key; only needed to judge new calls
uv sync
uv run streamlit run app.py
```

The repository ships with fetched calls and their judgements in `data/`, so the app works
straight away. **Refresh from the EU portal** in the sidebar fetches the current calls and
judges the ones that are new.

## How it works

1. **Fetch** (`calls.py`). Grant calls come from the public search API of the EU Funding &
   Tenders Portal: everything open or forthcoming, plus calls closed in the last 12 months.
   Stale index entries (marked open with a deadline years ago) and entries without a
   description are dropped. Each call keeps its title, deadlines, link, text and the budget
   rows of its own topic.
2. **Judge** (`score.py`). Each call is read once by a language model through GAIK's
   `extract_fields`. For every theme it returns a score from 0 to 100, a one-sentence reason
   and a quote from the call text; GAIK only returns a quote that stands in the text word
   for word. The theme descriptions the judge works from are in `themes.py`, condensed from
   CLIC's own theme pages and research agendas (`research/clic-reference.md`).
3. **Rank** (`app.py`). The sliders set how much each selected theme counts; the weights
   always add up to 100%. The ranking is the weighted sum of the saved theme scores, so
   moving a slider calls no model. A call is listed as relevant when at least one selected
   theme reaches the threshold (50 by default), so a strong single-theme call is not lost
   when that theme has a small weight.

## Commands

```bash
uv run python calls.py           # fetch calls into data/calls.json
uv run python score.py           # judge calls that have no score yet
uv run python score.py --all     # judge everything again, after editing themes.py
uv run python test_calls.py      # checks for fetching and filtering
```

## Limits

- Scores are a model's judgement, not a calibrated measure; the reason and quote are there
  so an expert can check each one quickly.
- Budget and funding per project are shown where the portal provides them.
- Tenders are left out; only grants and cascade funding are fetched.
