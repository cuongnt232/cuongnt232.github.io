# LTE Log Analyzer - Nokia EMIL Cell Trace

Tool phan tich log Nokia EMIL LTE Cell Trace (.lcbin format).

## Tinh nang

- Doc va parse file binary .lcbin (Nokia EMIL/L3 Analyzer format)
- Thong ke tat ca ban tin mang LTE: RRC, S1AP, NAS, X2AP
- Tinh toan KPI: RRC Setup SR, S1 Setup SR, E-RAB Setup SR, Handover SR
- Phat hien loi thiet lap (setup failure), drop
- Trich xuat du lieu do luong RSRP/RSRQ
- Thong ke theo tung cell/sector
- Xuat bao cao Excel nhieu sheet voi bieu do
- Dashboard web tuong tac voi Chart.js

## Cai dat

```bash
pip install -r requirements.txt
```

## Su dung

### Chay dashboard (bao gom Excel report):

```bash
python dashboard.py <duong_dan_file_lcbin>
```

Truy cap dashboard tai: http://localhost:5000

### Tai file Excel:

Click nut "Tai bao cao Excel" tren dashboard hoac truy cap:
http://localhost:5000/download_excel

## Cau truc module

- `lcbin_parser.py` - Parser file binary .lcbin
- `analyzer.py` - Phan tich va tinh KPI
- `excel_report.py` - Xuat bao cao Excel
- `dashboard.py` - Dashboard web Flask

## KPI duoc tinh

| KPI | Cong thuc |
|-----|-----------|
| RRC Setup SR | SecurityModeComplete / RRCConnectionRequest * 100 |
| S1 Setup SR | InitialContextSetupResponse / InitialContextSetupRequest * 100 |
| E-RAB Setup SR | E-RABSetupResponse / E-RABSetupRequest * 100 |
| Handover SR | HandoverRequestAck / HandoverRequest * 100 |
| NAS Attach SR | AttachAccept / AttachRequest * 100 |
