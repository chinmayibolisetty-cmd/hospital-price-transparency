# Dashboard

`index.html` is the interactive dashboard; `plotly.min.js` beside it is the charting library. Open `index.html` by double-clicking: it needs no server and no internet connection, as long as the two files stay in the same folder. All data is embedded in `index.html`.

## Pages

| Page | What it shows |
| --- | --- |
| Overview | Headline results and the price spread for each service |
| Price explorer | Map and table of hospitals for any service, colored relative to the median California hospital |
| Quality vs. price | The pre-registered star-rating estimate with every sensitivity check, star rating vs. price index, and the high-quality, lower-price list |
| Markets & systems | County market concentration (HHI), concentration vs. price, system vs. hospital variance, and what explains the price index |
| What drives price | Hospital vs. insurer share of rate variation, by service |
| Data & methods | Definitions, pre-registration tags, limits and sources |

Light and dark themes are included (the button at the top right, or the system setting).

## Rebuild

Nothing is fitted here. The page reads the dbt marts and the saved results in `analysis/results/`. After `dbt build` and `analysis/run_models.py`:

```bash
~/venvs/hpt/bin/python dashboard/build_dashboard.py
```

| File | Role |
| --- | --- |
| `build_dashboard.py` | Packs the data into JSON and writes `index.html` |
| `template.html` | Page layout, styles and chart code |
| `assets/ca_counties.json` | California county outlines, simplified from [us-atlas](https://github.com/topojson/us-atlas) (ISC license, © Michael Bostock), so the maps work offline |

## Reading it correctly

Prices are negotiated facility rates, not what a patient pays. Hospitals are never ranked on price alone: quality, data coverage and confidence intervals are shown alongside. See `analysis/RESULTS.md` for the full results and `analysis/PLAN.md` for the pre-registered plan.
