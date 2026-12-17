# Final report workflow

The course specification requires the final report to be typeset in LaTeX, use 12 pt font, contain a title page with all group members and student IDs, have an 8-page report body, and include Python code that reproduces every figure used in the report.

## Before final submission

1. Replace the three title-page placeholders with the actual group-member names and student IDs.
2. Generate every report figure with the Python scripts in `../python/`.
3. Replace the boxed figure placeholders in `AQI_Pulse_Final_Report.tex` with `\\includegraphics` calls to the generated files in `figures/`.
4. Verify that every interpretation in the report matches the fixed dataset used to generate the final figures.
5. Compile the LaTeX file and confirm the report body is exactly 8 pages, excluding the title page.
