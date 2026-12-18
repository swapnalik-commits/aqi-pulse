# Final report

`AQI_Pulse_Final_Report.pdf` is the submitted report. It meets the course specification:

- typeset in LaTeX, 12 pt font
- title page with all group members and student IDs (not counted)
- 8-page report body
- 8 figures of 8 distinct plot types, each with a caption that says what it shows and what it supports
- introduction, research questions, evidence for each question, limitations and conclusions

## Rebuild it

From the project root:

```bash
python3 python/generate_all_figures.py   # figures + stats.tex in report/figures/
cd report
latexmk -pdf AQI_Pulse_Final_Report.tex  # or: pdflatex twice
```

All numbers in the text come from `figures/stats.tex`, which the Python script writes. If the data in `data/` change, rerun both commands and the report updates itself.
