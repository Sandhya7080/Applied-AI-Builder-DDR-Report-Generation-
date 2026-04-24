<<<<<<< HEAD
# DDR Report Generation Project

This project was built for the AI Generalist assignment.

It reads the provided inspection report and thermal report PDFs, extracts important text and images, combines the findings, and generates a final client-ready DDR (Detailed Diagnostic Report) in PDF format.

## Objective

The goal of this project is to automate the creation of a structured DDR report from raw site inspection documents.

The system is designed to:
- extract relevant observations
- combine inspection and thermal findings logically
- avoid duplicate points
- handle missing or unclear information
- include relevant source images in the report
- generate a final PDF output in a clear format

## Input Files

The project uses:
- `Sample Report.pdf` for inspection observations
- `Thermal Images.pdf` for thermal readings and thermal image references

## Output File

Generated output:
- `Final_DDR_Report_Flat_103.pdf`

## Tech Stack

- Python
- `pypdf` for PDF text and image extraction
- `reportlab` for PDF generation
- `re` for text cleaning and parsing
- `pathlib` for file handling

## How It Works

1. Read the inspection and thermal PDF files
2. Extract text and images from the PDFs
3. Parse important observations from the inspection summary
4. Extract thermal readings like hotspot and coldspot values
5. Match thermal references where possible
6. Apply rule-based logic to generate:
   - area-wise observations
   - probable root cause
   - severity assessment
   - recommended actions
   - additional notes
7. Generate the final DDR as a PDF report

## Features

- extracts textual observations from source documents
- extracts relevant images from the PDFs
- combines inspection and thermal information
- marks missing information as `Not Available`
- keeps the output simple and client-friendly
- preserves ambiguity instead of inventing facts

## Main Script

Run:

```bash
python build_final_submission.py
```

## Project Files

- `build_final_submission.py` → main report generation script
- `Final_DDR_Report_Flat_103.pdf` → generated DDR output
- `Sample Report.pdf` → inspection input
- `Thermal Images.pdf` → thermal input

## Limitations

- some mapping between observations and thermal pages is rule-based
- the current version is designed around similar report structures
- image mapping can be improved further for more general cases

## Future Improvements

- improve automatic thermal-to-observation mapping
- reduce hardcoded assumptions
- add structured intermediate JSON output
- make the pipeline more general for different report formats

## Summary

This project is a Python-based DDR generation pipeline that extracts text and images from inspection and thermal PDFs, processes the findings, and creates a final structured diagnostic report in PDF format.
=======
# Applied-AI-Builder-DDR-Report-Generation-
>>>>>>> 0df2a93e681a0cd5887bf3f3423f27188d47997f
