# npm Download Comparison

The notebook is [npm_downloads_comparison.ipynb](/home/dogpawhat/compare-downloads/npm_downloads_comparison.ipynb).

Run it with the existing `uv` project:

```bash
uv run jupyter lab
```

The notebook builds one bar chart for the current npm `last-week` window and puts these on the same chart:

- `@tanstack/react-start`
- `@tanstack/react-router`
- `next@>=14`
- `react-router@^5`
- `react-router@^6`
- `react-router@^7`

It uses the public npm downloads API:

- package totals from `/downloads/point/last-week/{package}`
- per-version totals from `/versions/{package}/last-week`
