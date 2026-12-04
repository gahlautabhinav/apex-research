---
title: {{title}}
track: {{track}}
region: {{region}}
date: {{date}}
status: draft
ai_assisted: true
---

# {{title_text}}

## Question

<!-- FOUNDER: write this yourself — the one question this study answers. -->

## Hypothesis

<!-- FOUNDER: write this yourself — what you expect and why, before seeing results. -->

## Data

Sources, date range, universe, and how the data was cleaned.

## Method

What was tested and how (e.g. backtest rules, event windows, regressions).

## Results

Tables and charts from `output/`.

<!-- FOUNDER: write this yourself — your interpretation of the results. -->

## Robustness

- Variants tried: <N>
- Deflated Sharpe: <value, or n/a for non-market studies>
- Out-of-sample / holdout:
- Sensitivity checks:

## So what

<!-- FOUNDER: write this yourself — what this means for a strategy, a business or India. -->

## Limitations

- Survivorship bias: free price data excludes delisted stocks.
- Execution: signals use data up to the close of day t; trades fill at the close of day t+1 (`exec_lag=1`).

Reproduce: `.venv/Scripts/python -m apexlab run studies/{{dir}}`

*Research and education only, not investment advice. The author is not SEBI-registered.*
