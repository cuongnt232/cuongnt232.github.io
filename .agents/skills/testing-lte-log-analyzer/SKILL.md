# Testing LTE Log Analyzer

## Overview
The LTE Log Analyzer parses Nokia EMIL Cell Trace binary files (.lcbin) and provides a Flask web dashboard + Excel report.

## Prerequisites
- Python 3.x
- Dependencies: `pip install flask openpyxl`
- A `.lcbin` log file from Nokia EMIL L3 Analyzer

## Running the Dashboard
```bash
cd lte_log_analyzer
python dashboard.py <path_to_lcbin_file>
```
Dashboard serves at http://localhost:5000. Excel report auto-generated at `/tmp/LTE_Log_Analysis_Report.xlsx`.

Parsing may take 10-30 seconds depending on file size. Wait for the "Running on http://..." message before testing.

## Testing Checklist

### 1. Overview Tab (Tong Quan)
- Verify total record count matches parser output
- Check KPI cards: RRC Setup SR, S1 Setup SR, E-RAB Setup SR
- KPI color coding: red (< 95%), yellow (90-95%), green (>= 95%)
- Pie chart renders with RRC/S1AP/NAS segments
- Timeline chart shows message distribution over time
- File info section: eNodeB ID, timestamps, duration, cell count

### 2. RRC Tab
- RRC Setup Success Rate displayed
- Setup flow table: Connection Request, Security Mode Cmd/Cpl, Reject, Release
- Bar chart renders with RRC message flow

### 3. S1AP / E-RAB Tab
- S1 Setup SR, E-RAB Setup SR, Handover SR
- S1AP Messages table: Initial Context Setup Req/Resp, Handover counts
- E-RAB Messages table: Setup/Release/Modify Req/Resp
- Comparison bar chart renders

### 4. NAS Tab
- NAS Attach SR, Attach Request count, Service Request count
- NAS message distribution table with all message types

### 5. Cell/Sector Tab
- Shows per-cell statistics with Cell ID, message counts
- Columns: Cell ID, Tong ban tin, RRC Attempt, RRC Success, S1 Attempt, S1 Success, NAS Attach, NAS Accept

### 6. Loi & Drop (Failures) Tab
- Setup failure entries listed (e.g., RRC Connection Reject)
- Summary failures: RRC Setup Failure, S1 Initial Context Setup Failure
- Drop detection section
- Optimization suggestions based on KPI thresholds

### 7. All Messages Tab (Tat ca ban tin)
- Table with columns: STT, Thoi gian, Huong, Loai, Ban tin, Cell
- Shows up to 500 records from the total
- Verify timestamps are in HH:MM:SS format

### 8. Excel Download
- Click "Tai bao cao Excel" button on Overview tab
- Verify file downloads as .xlsx
- File contains multiple sheets: Summary, Message Distribution, RRC, S1AP/E-RAB, Failures, Cells, NAS, All Messages

## Known Issues
- NAS Attach SR may show 0% if AttachRequest sub_type mapping doesn't match the specific eNodeB firmware version. AttachAccept count confirms attach procedures are occurring.
- RSRP/RSRQ extraction uses byte-scanning heuristics and may produce inaccurate values for some record types.
- Message type mappings were reverse-engineered from sample files. Different eNodeB versions or trace configurations may need mapping adjustments.
- The parser skips chunks smaller than 42 bytes. This is intentional to handle padding/alignment chunks in the binary format.

## Devin Secrets Needed
None - this is a standalone tool with no external service dependencies.
