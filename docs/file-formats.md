# File formats

BayesCheck reads a file completely or refuses it with a reason. It never repairs one. The uploaded
bytes are stored unchanged.

| Format | Extensions | Read as |
| --- | --- | --- |
| Delimited text | `.csv`, `.tsv`, `.txt` | The exact text of every cell |
| Excel workbook | `.xlsx` | One worksheet; stored values written as text |

Not supported: `.xls`, `.xlsb`, `.xlsm`, `.ods`, Parquet and compressed files.

Default limits: 50 MB for each file, 5 million cells, 500 columns, 1 GB for all datasets, and 200 MB
for a workbook once it is decompressed. The README lists the settings that change them.

## All files

- The first row that is not blank holds the column names. Duplicate names are refused. A column
  without a name is reported with a warning.
- Empty cells and `NA`, `N/A`, `n/a`, `NaN`, `nan`, `NULL` and `null` count as missing. Their text
  stays visible.
- A column is numeric only if every value is a number that can be used without changing it. IDs such
  as `007` and very large whole numbers stay text.
- Dates are recognised in ISO 8601 form, such as `2026-12-31`. `31/12/2026` stays text, because the
  order of day and month is not certain.
- Blank rows are skipped with a warning. With a single column, they count as missing values.

## Delimited text

- Columns are separated by a comma, semicolon, tab or vertical bar. If more than one fits, you
  choose.
- UTF-8 and marked UTF-16 are detected. For other files you choose Windows-1252 or Latin-1.
- Every row needs the same number of values.
- A decimal comma, as in `1,5`, and thousands separators are not read as numbers.

## Excel workbooks

| In the workbook | In BayesCheck |
| --- | --- |
| Several visible worksheets | You choose one. Chart sheets are not listed. |
| Numbers | The stored number in its shortest exact form. Excel stores 0.29 as `0.28999999999999998`; it is shown as `0.29`. |
| Number formats, such as currency or rounding | Not applied. A warning says when the format shows percentages or leading zeros. |
| Dates | `2026-12-31` or `2026-12-31 13:05:00` |
| Times of day and durations | Text such as `13:05:00` or `30:00:00`, without statistics |
| Formulas | The result that was last saved, with a warning. Nothing is calculated. |
| Formulas without a saved result | Refused. Open and save the workbook in Excel to add the results. |
| Merged cells | Only the first cell has a value; the others count as missing, with a warning |
| Hidden rows and filters | Hidden rows are included, with a warning |
| Hidden worksheets | Not read unless you choose one |
| Errors such as `#N/A` | Kept as text, with a warning |
| Values beside the table, or a title above it | Refused, because those columns have no name |
| Comments, colours, images, charts, links | Ignored |
| Password, macros, `.xlsb` content, Strict Open XML | Refused |

Some details are easy to miss:

- An array formula marks only its first cell, so the warning about formulas counts one cell even if
  the results fill several. The values themselves are complete.
- Excel treats 1900 as a leap year. A date on the 29th of February 1900 stays the number `60`.
- Hidden *columns* are included without a warning.
- Excel itself keeps only 15 digits of a number. Longer IDs are damaged before BayesCheck sees them
  unless they were entered as text.

### What was tested

- **Microsoft Excel 2024 for Windows** (version 16.0, build 20729, English): 146 data cells of
  different kinds were compared with the values Excel itself reports. This covers text, numbers,
  number formats, percentages, dates in both date systems, times, durations, true/false, ordinary,
  shared, array and spilling formulas, errors, merged cells, filtered tables, hidden worksheets,
  chart sheets, comments and conditional formats. Some of these files are part of the automated tests
  (`backend/app/tests/excel_files`).
- Its Strict, `.xlsb`, `.xls` and password-protected files were confirmed to be refused, and its CSV
  and Unicode text exports to be read.
- **openpyxl** 3.1 and hand-made files, including damaged and hostile ones.

**Not tested:** other versions of Excel, Excel for Mac or the web, LibreOffice, Google Sheets, Numbers,
pivot tables, links to other workbooks and data models. They may work, but nobody has checked.
The date formats that are special to Chinese, Japanese and Korean Excel were tested only with
hand-made files.
