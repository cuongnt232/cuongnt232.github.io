"""
Excel Report Generator for LTE Log Analysis.
Creates multi-sheet Excel workbook with statistics, KPIs, and charts.
"""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import BarChart, PieChart, LineChart, Reference
from openpyxl.utils import get_column_letter
from analyzer import AnalysisResult
from lcbin_parser import LcbinFile
import datetime


# Style constants
HEADER_FONT = Font(name='Calibri', bold=True, size=12, color='FFFFFF')
HEADER_FILL = PatternFill(start_color='2F5496', end_color='2F5496', fill_type='solid')
SUBHEADER_FILL = PatternFill(start_color='D6E4F0', end_color='D6E4F0', fill_type='solid')
GOOD_FILL = PatternFill(start_color='C6EFCE', end_color='C6EFCE', fill_type='solid')
WARN_FILL = PatternFill(start_color='FFEB9C', end_color='FFEB9C', fill_type='solid')
BAD_FILL = PatternFill(start_color='FFC7CE', end_color='FFC7CE', fill_type='solid')
TITLE_FONT = Font(name='Calibri', bold=True, size=14, color='2F5496')
KPI_FONT = Font(name='Calibri', bold=True, size=11)
THIN_BORDER = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin')
)


def apply_header_style(ws, row, max_col):
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = THIN_BORDER


def apply_border(ws, min_row, max_row, max_col):
    for row in range(min_row, max_row + 1):
        for col in range(1, max_col + 1):
            ws.cell(row=row, column=col).border = THIN_BORDER


def kpi_color(value, good_threshold=95, warn_threshold=90):
    if value >= good_threshold:
        return GOOD_FILL
    elif value >= warn_threshold:
        return WARN_FILL
    else:
        return BAD_FILL


def create_summary_sheet(wb, result: AnalysisResult):
    ws = wb.active
    ws.title = "Tong Quan"

    # Title
    ws.merge_cells('A1:F1')
    ws['A1'] = 'BAO CAO PHAN TICH LOG LTE - NOKIA EMIL CELL TRACE'
    ws['A1'].font = Font(name='Calibri', bold=True, size=16, color='2F5496')
    ws['A1'].alignment = Alignment(horizontal='center')

    # File Info
    row = 3
    ws.cell(row=row, column=1, value='THONG TIN FILE LOG').font = TITLE_FONT
    row += 1
    info_data = [
        ('Ten file', result.filename),
        ('Kich thuoc', f'{result.file_size / 1024 / 1024:.2f} MB'),
        ('eNodeB ID', str(result.enb_id)),
        ('Thoi gian bat dau', result.start_time.strftime('%Y-%m-%d %H:%M:%S UTC') if result.start_time else 'N/A'),
        ('Thoi gian ket thuc', result.end_time.strftime('%Y-%m-%d %H:%M:%S UTC') if result.end_time else 'N/A'),
        ('Thoi luong', f'{result.duration_seconds:.0f} giay ({result.duration_seconds/60:.1f} phut)'),
        ('Tong so ban tin', str(result.total_records)),
        ('Tong so chunk', str(result.total_chunks)),
        ('So cell/sector', str(len(result.unique_cells))),
    ]
    for label, value in info_data:
        ws.cell(row=row, column=1, value=label).font = Font(bold=True)
        ws.cell(row=row, column=2, value=value)
        row += 1

    # KPI Summary
    row += 1
    ws.cell(row=row, column=1, value='CHI SO KPI CHINH').font = TITLE_FONT
    row += 1

    headers = ['Chi so', 'Yeu cau', 'Thanh cong', 'That bai', 'Ty le (%)', 'Danh gia']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 6)
    row += 1

    kpi_data = [
        ('RRC Connection Setup',
         result.rrc_connection_request,
         result.rrc_connection_setup_complete,
         result.rrc_connection_request - result.rrc_connection_setup_complete,
         result.rrc_setup_success_rate),
        ('S1 Initial Context Setup',
         result.s1_initial_context_setup_request,
         result.s1_initial_context_setup_response,
         result.s1_initial_context_setup_request - result.s1_initial_context_setup_response,
         result.s1_setup_success_rate),
        ('E-RAB Setup',
         result.erab_setup_request,
         result.erab_setup_response,
         result.erab_setup_request - result.erab_setup_response,
         result.erab_setup_success_rate),
        ('NAS Attach',
         result.nas_attach_request,
         result.nas_attach_accept,
         result.nas_attach_request - result.nas_attach_accept,
         result.nas_attach_success_rate),
        ('Handover',
         result.handover_required,
         result.handover_command,
         result.handover_required - result.handover_command,
         result.handover_success_rate),
    ]

    for kpi_name, req, succ, fail, rate in kpi_data:
        ws.cell(row=row, column=1, value=kpi_name).font = KPI_FONT
        ws.cell(row=row, column=2, value=req)
        ws.cell(row=row, column=3, value=succ)
        ws.cell(row=row, column=4, value=fail)
        ws.cell(row=row, column=5, value=f'{rate:.1f}')
        rating = 'Tot' if rate >= 95 else ('Trung binh' if rate >= 90 else 'Kem')
        ws.cell(row=row, column=6, value=rating)
        if req > 0:
            ws.cell(row=row, column=5).fill = kpi_color(rate)
            ws.cell(row=row, column=6).fill = kpi_color(rate)
        row += 1

    apply_border(ws, row - len(kpi_data), row - 1, 6)

    # Additional Stats
    row += 1
    ws.cell(row=row, column=1, value='THONG KE BO SUNG').font = TITLE_FONT
    row += 1
    extra_data = [
        ('RRC Connection Release', result.rrc_connection_release),
        ('RRC Connection Reject', result.rrc_connection_reject),
        ('RRC Reconfiguration', result.rrc_connection_reconfiguration),
        ('RRC Reconfig Complete', result.rrc_connection_reconfig_complete),
        ('E-RAB Modify Request', result.erab_modify_request),
        ('E-RAB Modify Response', result.erab_modify_response),
        ('E-RAB Release Command', result.erab_release_command),
        ('E-RAB Release Response', result.erab_release_response),
        ('UE Context Release Cmd', result.ue_context_release_command),
        ('UE Context Release Cpl', result.ue_context_release_complete),
        ('NAS Service Request', result.nas_service_request),
    ]
    for label, value in extra_data:
        ws.cell(row=row, column=1, value=label).font = Font(bold=True)
        ws.cell(row=row, column=2, value=value)
        row += 1

    # Set column widths
    ws.column_dimensions['A'].width = 30
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 15
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 15
    ws.column_dimensions['F'].width = 15


def create_message_distribution_sheet(wb, result: AnalysisResult):
    ws = wb.create_sheet("Phan Bo Ban Tin")

    # Title
    ws.merge_cells('A1:D1')
    ws['A1'] = 'PHAN BO CAC LOAI BAN TIN'
    ws['A1'].font = TITLE_FONT

    # By Category
    row = 3
    ws.cell(row=row, column=1, value='Phan loai').font = TITLE_FONT
    row += 1
    headers = ['Loai ban tin', 'So luong', 'Ty le (%)']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 3)
    row += 1

    total = sum(result.message_category_counts.values()) or 1
    cat_start_row = row
    for cat, count in sorted(result.message_category_counts.items(), key=lambda x: -x[1]):
        ws.cell(row=row, column=1, value=cat)
        ws.cell(row=row, column=2, value=count)
        ws.cell(row=row, column=3, value=f'{count/total*100:.1f}')
        row += 1
    apply_border(ws, cat_start_row, row - 1, 3)

    # Pie chart for categories
    if len(result.message_category_counts) > 0:
        chart = PieChart()
        chart.title = "Phan bo theo loai"
        chart.style = 10
        data = Reference(ws, min_col=2, min_row=cat_start_row - 1,
                         max_row=row - 1)
        cats = Reference(ws, min_col=1, min_row=cat_start_row,
                         max_row=row - 1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.width = 18
        chart.height = 12
        ws.add_chart(chart, "E3")

    # By Direction
    row += 1
    ws.cell(row=row, column=1, value='Huong ban tin').font = TITLE_FONT
    row += 1
    headers = ['Huong', 'So luong']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 2)
    row += 1
    for dir_name, count in result.direction_counts.items():
        ws.cell(row=row, column=1, value=dir_name)
        ws.cell(row=row, column=2, value=count)
        row += 1

    # Detailed message types
    row += 1
    ws.cell(row=row, column=1, value='Chi tiet loai ban tin').font = TITLE_FONT
    row += 1
    headers = ['Loai ban tin', 'So luong', 'Ty le (%)']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 3)
    row += 1

    detail_start = row
    for mt, count in sorted(result.message_type_counts.items(), key=lambda x: -x[1]):
        ws.cell(row=row, column=1, value=mt)
        ws.cell(row=row, column=2, value=count)
        ws.cell(row=row, column=3, value=f'{count/total*100:.1f}')
        row += 1
    apply_border(ws, detail_start, row - 1, 3)

    ws.column_dimensions['A'].width = 45
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 15


def create_rrc_analysis_sheet(wb, result: AnalysisResult):
    ws = wb.create_sheet("RRC Analysis")

    ws.merge_cells('A1:F1')
    ws['A1'] = 'PHAN TICH BAN TIN RRC'
    ws['A1'].font = TITLE_FONT

    row = 3
    ws.cell(row=row, column=1, value='Thong ke RRC').font = TITLE_FONT
    row += 1
    headers = ['Ban tin RRC', 'So luong', 'Huong', 'Mo ta']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 4)
    row += 1

    rrc_data = [
        ('RRC Connection Request', result.rrc_connection_request, 'UL', 'UE gui yeu cau ket noi RRC'),
        ('Security Mode Command', result.rrc_connection_setup, 'DL', 'eNB gui lenh bao mat'),
        ('Security Mode Complete', result.rrc_connection_setup_complete, 'UL', 'UE hoan thanh bao mat'),
        ('RRC Connection Reject', result.rrc_connection_reject, 'DL', 'eNB tu choi ket noi RRC'),
        ('RRC Reconfiguration', result.rrc_connection_reconfiguration, 'DL', 'eNB gui cau hinh lai RRC'),
        ('RRC Reconfig Complete', result.rrc_connection_reconfig_complete, 'UL', 'UE hoan thanh cau hinh lai'),
        ('RRC Connection Release', result.rrc_connection_release, 'DL', 'eNB giai phong ket noi RRC'),
        ('UL-DCCH Message', result.message_type_counts.get('UL-DCCH-Message', 0), 'UL', 'Ban tin kenh dieu khien UL'),
        ('DL-DCCH Message', result.message_type_counts.get('DL-DCCH-Message', 0), 'DL', 'Ban tin kenh dieu khien DL'),
    ]

    for name, count, direction, desc in rrc_data:
        ws.cell(row=row, column=1, value=name)
        ws.cell(row=row, column=2, value=count)
        ws.cell(row=row, column=3, value=direction)
        ws.cell(row=row, column=4, value=desc)
        row += 1

    # RRC Setup Flow
    row += 1
    ws.cell(row=row, column=1, value='Luong thiet lap RRC').font = TITLE_FONT
    row += 1
    flow_data = [
        ('1. RRC Connection Request (UE -> eNB)', result.rrc_connection_request),
        ('2. Security Mode Command (eNB -> UE)', result.rrc_connection_setup),
        ('3. Security Mode Complete (UE -> eNB)', result.rrc_connection_setup_complete),
        ('4. RRC Connection Reject (eNB -> UE)', result.rrc_connection_reject),
        ('RRC Setup Success Rate', f'{result.rrc_setup_success_rate:.1f}%'),
    ]
    for step, val in flow_data:
        ws.cell(row=row, column=1, value=step).font = Font(bold=True)
        ws.cell(row=row, column=2, value=val)
        row += 1

    ws.column_dimensions['A'].width = 40
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 10
    ws.column_dimensions['D'].width = 45


def create_s1_erab_sheet(wb, result: AnalysisResult):
    ws = wb.create_sheet("S1AP-ERAB Analysis")

    ws.merge_cells('A1:F1')
    ws['A1'] = 'PHAN TICH S1AP VA E-RAB'
    ws['A1'].font = TITLE_FONT

    # S1AP
    row = 3
    ws.cell(row=row, column=1, value='S1AP Signaling').font = TITLE_FONT
    row += 1
    headers = ['Ban tin S1AP', 'So luong', 'Mo ta']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 3)
    row += 1

    s1_data = [
        ('Initial Context Setup Request', result.s1_initial_context_setup_request, 'MME yeu cau thiet lap context'),
        ('Initial Context Setup Response', result.s1_initial_context_setup_response, 'eNB phan hoi thiet lap context'),
        ('Handover Required', result.handover_required, 'eNB yeu cau chuyen giao'),
        ('Handover Command', result.handover_command, 'MME gui lenh chuyen giao'),
        ('UE Context Release Command', result.ue_context_release_command, 'Lenh giai phong UE context'),
        ('UE Context Release Complete', result.ue_context_release_complete, 'Hoan thanh giai phong UE context'),
    ]
    for name, count, desc in s1_data:
        ws.cell(row=row, column=1, value=name)
        ws.cell(row=row, column=2, value=count)
        ws.cell(row=row, column=3, value=desc)
        row += 1

    # E-RAB
    row += 1
    ws.cell(row=row, column=1, value='E-RAB (Radio Access Bearer)').font = TITLE_FONT
    row += 1
    headers = ['Ban tin E-RAB', 'So luong', 'Mo ta']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 3)
    row += 1

    erab_data = [
        ('E-RAB Setup Request', result.erab_setup_request, 'Yeu cau thiet lap bearer'),
        ('E-RAB Setup Response', result.erab_setup_response, 'Phan hoi thiet lap bearer'),
        ('E-RAB Modify Request', result.erab_modify_request, 'Yeu cau sua doi bearer'),
        ('E-RAB Modify Response', result.erab_modify_response, 'Phan hoi sua doi bearer'),
        ('E-RAB Release Command', result.erab_release_command, 'Lenh giai phong bearer'),
        ('E-RAB Release Response', result.erab_release_response, 'Phan hoi giai phong bearer'),
    ]
    for name, count, desc in erab_data:
        ws.cell(row=row, column=1, value=name)
        ws.cell(row=row, column=2, value=count)
        ws.cell(row=row, column=3, value=desc)
        row += 1

    # KPIs
    row += 1
    ws.cell(row=row, column=1, value='Chi so KPI').font = TITLE_FONT
    row += 1
    kpi_list = [
        ('S1 Setup Success Rate', f'{result.s1_setup_success_rate:.1f}%'),
        ('E-RAB Setup Success Rate', f'{result.erab_setup_success_rate:.1f}%'),
        ('Handover Success Rate', f'{result.handover_success_rate:.1f}%'),
    ]
    for k, v in kpi_list:
        ws.cell(row=row, column=1, value=k).font = KPI_FONT
        ws.cell(row=row, column=2, value=v)
        row += 1

    ws.column_dimensions['A'].width = 40
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 45


def create_failure_sheet(wb, result: AnalysisResult):
    ws = wb.create_sheet("Loi va Drop")

    ws.merge_cells('A1:F1')
    ws['A1'] = 'PHAN TICH LOI VA DROP'
    ws['A1'].font = TITLE_FONT

    # Failures
    row = 3
    ws.cell(row=row, column=1, value='Cac loi thiet lap (Setup Failures)').font = TITLE_FONT
    row += 1
    headers = ['Thoi gian', 'Loai loi', 'Cell', 'Huong', 'Chi tiet']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 5)
    row += 1

    if result.failures:
        for f in result.failures:
            ws.cell(row=row, column=1, value=f.get('time', '-'))
            ws.cell(row=row, column=2, value=f.get('type', '-'))
            ws.cell(row=row, column=3, value=f.get('cell', '-'))
            ws.cell(row=row, column=4, value=f.get('direction', '-'))
            ws.cell(row=row, column=5, value=f.get('details', '-'))
            ws.cell(row=row, column=2).fill = BAD_FILL
            row += 1
    else:
        ws.cell(row=row, column=1, value='Khong phat hien loi thiet lap')
        ws.cell(row=row, column=1).fill = GOOD_FILL
        row += 1

    # Drops
    row += 1
    ws.cell(row=row, column=1, value='Phat hien Drop').font = TITLE_FONT
    row += 1
    if result.drops:
        headers = ['Loai', 'So luong', 'Chi tiet']
        for i, h in enumerate(headers, 1):
            ws.cell(row=row, column=i, value=h)
        apply_header_style(ws, row, 3)
        row += 1
        for d in result.drops:
            ws.cell(row=row, column=1, value=d.get('type', '-'))
            ws.cell(row=row, column=2, value=d.get('count', 0))
            ws.cell(row=row, column=3, value=d.get('details', '-'))
            ws.cell(row=row, column=1).fill = BAD_FILL
            row += 1
    else:
        ws.cell(row=row, column=1, value='Khong phat hien drop bat thuong')
        ws.cell(row=row, column=1).fill = GOOD_FILL

    # Optimization suggestions
    row += 2
    ws.cell(row=row, column=1, value='DE XUAT TOI UU').font = TITLE_FONT
    row += 1

    suggestions = []
    if result.rrc_setup_success_rate < 95 and result.rrc_connection_request > 0:
        suggestions.append(
            f'RRC Setup SR = {result.rrc_setup_success_rate:.1f}% (< 95%): '
            f'Kiem tra nhieu, cong suat phat, overload. '
            f'Tang cong suat PDCCH, kiem tra RSRP/RSRQ vung phu.')
    if result.s1_setup_success_rate < 95 and result.s1_initial_context_setup_request > 0:
        suggestions.append(
            f'S1 Setup SR = {result.s1_setup_success_rate:.1f}% (< 95%): '
            f'Kiem tra ket noi S1 toi MME, thong luong backhaul.')
    if result.erab_setup_success_rate < 95 and result.erab_setup_request > 0:
        suggestions.append(
            f'E-RAB Setup SR = {result.erab_setup_success_rate:.1f}% (< 95%): '
            f'Kiem tra tai nguyen PRB, cau hinh QCI, admission control.')
    if result.handover_success_rate < 90 and result.handover_required > 0:
        suggestions.append(
            f'HO SR = {result.handover_success_rate:.1f}% (< 90%): '
            f'Kiem tra neighbor list, gia tri offset HO, vung overlap.')
    if result.rrc_connection_reject > 0:
        suggestions.append(
            f'Co {result.rrc_connection_reject} RRC Reject: '
            f'Kiem tra max UE capacity, resource utilization.')
    if result.drops:
        suggestions.append(
            'Phat hien drop: Kiem tra RSRP/RSRQ, nhieu co-channel, '
            'cau hinh timer T310/T311, uplink coverage.')

    if not suggestions:
        suggestions.append('Tat ca cac chi so KPI trong nguong cho phep. Tiep tuc giam sat.')

    for s in suggestions:
        ws.cell(row=row, column=1, value=s)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=5)
        row += 1

    ws.column_dimensions['A'].width = 20
    ws.column_dimensions['B'].width = 25
    ws.column_dimensions['C'].width = 15
    ws.column_dimensions['D'].width = 10
    ws.column_dimensions['E'].width = 60


def create_cell_stats_sheet(wb, result: AnalysisResult):
    ws = wb.create_sheet("Cell Stats")

    ws.merge_cells('A1:H1')
    ws['A1'] = 'THONG KE THEO CELL/SECTOR'
    ws['A1'].font = TITLE_FONT

    row = 3
    headers = ['Cell ID', 'Tong ban tin', 'RRC Attempt', 'RRC Success',
               'S1 Attempt', 'S1 Success', 'NAS Attach Req', 'NAS Attach Accept']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 8)
    row += 1

    for cell_id in sorted(result.cell_stats.keys()):
        cs = result.cell_stats[cell_id]
        ws.cell(row=row, column=1, value=f'0x{cell_id:04x}')
        ws.cell(row=row, column=2, value=cs.total_messages)
        ws.cell(row=row, column=3, value=cs.rrc_setup_attempt)
        ws.cell(row=row, column=4, value=cs.rrc_setup_success)
        ws.cell(row=row, column=5, value=cs.s1_setup_attempt)
        ws.cell(row=row, column=6, value=cs.s1_setup_success)
        ws.cell(row=row, column=7, value=cs.nas_attach_request)
        ws.cell(row=row, column=8, value=cs.nas_attach_accept)
        row += 1

    apply_border(ws, 3, row - 1, 8)

    # Bar chart for cell distribution
    if len(result.cell_stats) > 1:
        chart = BarChart()
        chart.title = "Phan bo ban tin theo cell"
        chart.style = 10
        chart.x_axis.title = "Cell"
        chart.y_axis.title = "So luong"
        data = Reference(ws, min_col=2, min_row=3, max_row=row - 1, max_col=2)
        cats = Reference(ws, min_col=1, min_row=4, max_row=row - 1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.shape = 4
        chart.width = 25
        chart.height = 15
        ws.add_chart(chart, f"A{row + 2}")

    for col in range(1, 9):
        ws.column_dimensions[get_column_letter(col)].width = 18


def create_nas_sheet(wb, result: AnalysisResult):
    ws = wb.create_sheet("NAS Analysis")

    ws.merge_cells('A1:D1')
    ws['A1'] = 'PHAN TICH NAS (Non-Access Stratum)'
    ws['A1'].font = TITLE_FONT

    row = 3
    ws.cell(row=row, column=1, value='NAS Message Statistics').font = TITLE_FONT
    row += 1
    headers = ['Ban tin NAS', 'So luong', 'Mo ta']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 3)
    row += 1

    nas_msgs = []
    for mt, count in sorted(result.message_type_counts.items(), key=lambda x: -x[1]):
        if 'NAS' in mt:
            desc = ''
            if 'Attach' in mt and 'Request' in mt:
                desc = 'UE yeu cau dang ky mang'
            elif 'Attach' in mt and 'Accept' in mt:
                desc = 'Mang chap nhan dang ky'
            elif 'Service' in mt:
                desc = 'UE yeu cau dich vu'
            elif 'EMM' in mt:
                desc = 'Ban tin quan ly di dong EMM'
            elif 'ESM' in mt:
                desc = 'Ban tin quan ly phien ESM'
            else:
                desc = 'Ban tin NAS khac'
            nas_msgs.append((mt, count, desc))

    for name, count, desc in nas_msgs:
        ws.cell(row=row, column=1, value=name)
        ws.cell(row=row, column=2, value=count)
        ws.cell(row=row, column=3, value=desc)
        row += 1

    row += 1
    ws.cell(row=row, column=1, value='NAS Attach Success Rate').font = KPI_FONT
    ws.cell(row=row, column=2, value=f'{result.nas_attach_success_rate:.1f}%')

    ws.column_dimensions['A'].width = 35
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 40


def create_all_messages_sheet(wb, parsed_file: LcbinFile):
    ws = wb.create_sheet("All Messages")

    ws.merge_cells('A1:H1')
    ws['A1'] = 'DANH SACH TAT CA BAN TIN'
    ws['A1'].font = TITLE_FONT

    row = 3
    headers = ['STT', 'Thoi gian', 'Huong', 'Loai', 'Ban tin', 'Cell ID', 'eNB ID', 'Do dai (bytes)']
    for i, h in enumerate(headers, 1):
        ws.cell(row=row, column=i, value=h)
    apply_header_style(ws, row, 8)
    row += 1

    for i, rec in enumerate(parsed_file.records[:5000], 1):  # Limit to 5000 rows
        ws.cell(row=row, column=1, value=i)
        ws.cell(row=row, column=2, value=rec.timestamp.strftime('%H:%M:%S.') + f'{rec.sub_timestamp:06d}'[:3])
        ws.cell(row=row, column=3, value=rec.direction)
        ws.cell(row=row, column=4, value=rec.message_category)
        ws.cell(row=row, column=5, value=rec.message_type)
        ws.cell(row=row, column=6, value=f'0x{rec.cell_sector_id:04x}')
        ws.cell(row=row, column=7, value=rec.enb_id)
        ws.cell(row=row, column=8, value=rec.length)
        row += 1

    for col, width in [(1, 8), (2, 18), (3, 8), (4, 10), (5, 40), (6, 12), (7, 12), (8, 15)]:
        ws.column_dimensions[get_column_letter(col)].width = width


def generate_excel_report(parsed_file: LcbinFile, result: AnalysisResult, output_path: str):
    """Generate complete Excel report."""
    wb = Workbook()

    create_summary_sheet(wb, result)
    create_message_distribution_sheet(wb, result)
    create_rrc_analysis_sheet(wb, result)
    create_s1_erab_sheet(wb, result)
    create_failure_sheet(wb, result)
    create_cell_stats_sheet(wb, result)
    create_nas_sheet(wb, result)
    create_all_messages_sheet(wb, parsed_file)

    wb.save(output_path)
    return output_path
