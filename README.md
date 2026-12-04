# Abhinav Gahlaut — Research

Independent research on how money works, at the micro and macro level, across
India and China. Four tracks share one method
(question → hypothesis → data → method → results → robustness → so what → limitations):

- **Markets (India):** systematic and factor strategies on NSE, tested with realistic
  Indian costs, out-of-sample holdouts and multiple-testing corrections.
- **Macro & policy (India + China):** RBI and PBoC, inflation, capital flows, budgets,
  five-year plans, industrial policy.
- **Business & industry (India + China):** business-model teardowns from filings, and
  what China's industrial playbooks mean for India.
- **Hedge-fund craft:** portfolio construction, risk, position sizing.

**How this is made.** I own every study's question, hypothesis, interpretation and
conclusions. Claude (Anthropic) assists with code, data pipelines and first drafts,
which I then rewrite.

Research and education only, not investment advice. The author is not SEBI-registered.

## Quickstart

```bash
py -3.10 -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev,site]"
.venv/Scripts/python -m pytest                       # offline test suite
.venv/Scripts/python -m apexlab new my-study --title "..." --track markets --region india
.venv/Scripts/python -m apexlab run studies/001-my-study
```

Code: MIT (`LICENSE`). Write-ups and notes: CC BY 4.0 (`LICENSE-CONTENT`).
