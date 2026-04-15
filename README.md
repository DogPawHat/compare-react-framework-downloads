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

# Why is React Router split out

react-router v7 has been out for neary 2 years and yet v6 is still huge. What gives?

Well, i'll need to do some more trend analysis, but in a nutshell: Lovable

Lovable has, since it's launch based on 3.5 Sonnet, alwayed used a template that has v6 as it's base. I belive this reduces massifly the amount of prompt and context tuning they have to do, since react-router v6 mostly shares the api with v5. so they belive making it churn out v6 code is a lot more simplier then the new patterns in v7.
