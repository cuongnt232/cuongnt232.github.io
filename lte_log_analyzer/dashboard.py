"""
Web Dashboard for LTE Log Analysis.
Flask-based dashboard with Chart.js visualizations.
"""

from flask import Flask, render_template_string, send_file, request, jsonify
import json
import os
import sys

from lcbin_parser import parse_lcbin, LcbinFile
from analyzer import analyze_lcbin, AnalysisResult
from excel_report import generate_excel_report

app = Flask(__name__)

# Global state
current_result: AnalysisResult = None
current_parsed: LcbinFile = None
excel_path: str = None

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LTE Log Analyzer - Nokia EMIL</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f0f2f5; color: #333; }
        
        .header {
            background: linear-gradient(135deg, #1a237e, #283593);
            color: white; padding: 20px 30px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.3);
        }
        .header h1 { font-size: 24px; margin-bottom: 5px; }
        .header .subtitle { font-size: 14px; opacity: 0.8; }
        
        .nav-tabs {
            background: #283593; display: flex; padding: 0 30px;
            border-bottom: 2px solid #3949ab;
        }
        .nav-tab {
            padding: 12px 24px; color: rgba(255,255,255,0.7); cursor: pointer;
            border-bottom: 3px solid transparent; transition: all 0.3s;
            font-weight: 500;
        }
        .nav-tab:hover { color: white; background: rgba(255,255,255,0.1); }
        .nav-tab.active { color: white; border-bottom-color: #ff9800; }
        
        .container { max-width: 1400px; margin: 0 auto; padding: 20px; }
        .tab-content { display: none; }
        .tab-content.active { display: block; }
        
        .card {
            background: white; border-radius: 12px; padding: 24px;
            margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08);
        }
        .card h3 { color: #1a237e; margin-bottom: 16px; font-size: 18px; }
        
        .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
        .grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 20px; }
        .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; }
        
        .kpi-card {
            background: white; border-radius: 12px; padding: 20px;
            text-align: center; box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            border-left: 4px solid #1a237e;
        }
        .kpi-card .kpi-value { font-size: 32px; font-weight: 700; color: #1a237e; }
        .kpi-card .kpi-label { font-size: 13px; color: #666; margin-top: 5px; }
        .kpi-card .kpi-rate { font-size: 16px; font-weight: 600; margin-top: 8px; }
        .kpi-good { border-left-color: #4caf50; }
        .kpi-good .kpi-rate { color: #4caf50; }
        .kpi-warn { border-left-color: #ff9800; }
        .kpi-warn .kpi-rate { color: #ff9800; }
        .kpi-bad { border-left-color: #f44336; }
        .kpi-bad .kpi-rate { color: #f44336; }
        
        table { width: 100%; border-collapse: collapse; }
        th { background: #1a237e; color: white; padding: 12px 16px; text-align: left; font-size: 13px; }
        td { padding: 10px 16px; border-bottom: 1px solid #e0e0e0; font-size: 13px; }
        tr:hover { background: #f5f5f5; }
        
        .badge {
            display: inline-block; padding: 3px 10px; border-radius: 12px;
            font-size: 11px; font-weight: 600;
        }
        .badge-green { background: #e8f5e9; color: #2e7d32; }
        .badge-red { background: #fce4ec; color: #c62828; }
        .badge-orange { background: #fff3e0; color: #e65100; }
        .badge-blue { background: #e3f2fd; color: #1565c0; }
        
        .info-grid { display: grid; grid-template-columns: 200px 1fr; gap: 8px; }
        .info-label { font-weight: 600; color: #555; }
        .info-value { color: #333; }
        
        .chart-container { position: relative; height: 350px; }
        
        .download-btn {
            display: inline-block; padding: 12px 24px; background: #4caf50;
            color: white; text-decoration: none; border-radius: 8px;
            font-weight: 600; transition: background 0.3s;
        }
        .download-btn:hover { background: #388e3c; }
        
        .suggestion-box {
            background: #fff3e0; border-left: 4px solid #ff9800;
            padding: 16px; margin: 8px 0; border-radius: 4px;
        }
        .failure-box {
            background: #fce4ec; border-left: 4px solid #f44336;
            padding: 12px 16px; margin: 8px 0; border-radius: 4px;
        }
        .success-box {
            background: #e8f5e9; border-left: 4px solid #4caf50;
            padding: 12px 16px; margin: 8px 0; border-radius: 4px;
        }
        
        @media (max-width: 768px) {
            .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>LTE Log Analyzer - Nokia EMIL Cell Trace</h1>
        <div class="subtitle">
            eNodeB ID: {{ data.enb_id }} | 
            {{ data.start_time }} - {{ data.end_time }} |
            {{ data.total_records }} ban tin | {{ data.duration }}
        </div>
    </div>
    
    <div class="nav-tabs">
        <div class="nav-tab active" onclick="showTab('overview')">Tong Quan</div>
        <div class="nav-tab" onclick="showTab('rrc')">RRC</div>
        <div class="nav-tab" onclick="showTab('s1ap')">S1AP / E-RAB</div>
        <div class="nav-tab" onclick="showTab('nas')">NAS</div>
        <div class="nav-tab" onclick="showTab('cells')">Cell/Sector</div>
        <div class="nav-tab" onclick="showTab('failures')">Loi & Drop</div>
        <div class="nav-tab" onclick="showTab('messages')">Tat ca ban tin</div>
    </div>
    
    <div class="container">
        <!-- OVERVIEW TAB -->
        <div id="tab-overview" class="tab-content active">
            <div class="grid-4" style="margin-bottom: 20px;">
                <div class="kpi-card">
                    <div class="kpi-value">{{ data.total_records }}</div>
                    <div class="kpi-label">Tong so ban tin</div>
                </div>
                <div class="kpi-card {{ 'kpi-good' if data.rrc_sr >= 95 else ('kpi-warn' if data.rrc_sr >= 90 else 'kpi-bad') }}">
                    <div class="kpi-value">{{ data.rrc_sr }}%</div>
                    <div class="kpi-label">RRC Setup SR</div>
                    <div class="kpi-rate">{{ data.rrc_req }} req / {{ data.rrc_succ }} succ</div>
                </div>
                <div class="kpi-card {{ 'kpi-good' if data.s1_sr >= 95 else ('kpi-warn' if data.s1_sr >= 90 else 'kpi-bad') }}">
                    <div class="kpi-value">{{ data.s1_sr }}%</div>
                    <div class="kpi-label">S1 Setup SR</div>
                    <div class="kpi-rate">{{ data.s1_req }} req / {{ data.s1_succ }} succ</div>
                </div>
                <div class="kpi-card {{ 'kpi-good' if data.erab_sr >= 95 else ('kpi-warn' if data.erab_sr >= 90 else 'kpi-bad') }}">
                    <div class="kpi-value">{{ data.erab_sr }}%</div>
                    <div class="kpi-label">E-RAB Setup SR</div>
                    <div class="kpi-rate">{{ data.erab_req }} req / {{ data.erab_succ }} succ</div>
                </div>
            </div>
            
            <div class="grid-2">
                <div class="card">
                    <h3>Thong tin file log</h3>
                    <div class="info-grid">
                        <div class="info-label">Ten file:</div><div class="info-value">{{ data.filename }}</div>
                        <div class="info-label">Kich thuoc:</div><div class="info-value">{{ data.file_size_mb }} MB</div>
                        <div class="info-label">eNodeB ID:</div><div class="info-value">{{ data.enb_id }}</div>
                        <div class="info-label">Bat dau:</div><div class="info-value">{{ data.start_time }}</div>
                        <div class="info-label">Ket thuc:</div><div class="info-value">{{ data.end_time }}</div>
                        <div class="info-label">Thoi luong:</div><div class="info-value">{{ data.duration }}</div>
                        <div class="info-label">So cell/sector:</div><div class="info-value">{{ data.num_cells }}</div>
                        <div class="info-label">So chunk:</div><div class="info-value">{{ data.total_chunks }}</div>
                    </div>
                    <br>
                    <a href="/download_excel" class="download-btn">Tai bao cao Excel</a>
                </div>
                <div class="card">
                    <h3>Phan bo loai ban tin</h3>
                    <div class="chart-container">
                        <canvas id="catPieChart"></canvas>
                    </div>
                </div>
            </div>
            
            <div class="card">
                <h3>Phan bo ban tin theo thoi gian</h3>
                <div class="chart-container">
                    <canvas id="timelineChart"></canvas>
                </div>
            </div>
            
            <div class="card">
                <h3>Top ban tin (theo so luong)</h3>
                <table>
                    <thead><tr><th>STT</th><th>Loai ban tin</th><th>So luong</th><th>Ty le</th></tr></thead>
                    <tbody>
                    {% for msg in data.top_messages %}
                    <tr>
                        <td>{{ loop.index }}</td>
                        <td>{{ msg.name }}</td>
                        <td>{{ msg.count }}</td>
                        <td><span class="badge badge-blue">{{ msg.pct }}%</span></td>
                    </tr>
                    {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
        
        <!-- RRC TAB -->
        <div id="tab-rrc" class="tab-content">
            <div class="grid-3" style="margin-bottom: 20px;">
                <div class="kpi-card {{ 'kpi-good' if data.rrc_sr >= 95 else 'kpi-bad' }}">
                    <div class="kpi-value">{{ data.rrc_sr }}%</div>
                    <div class="kpi-label">RRC Setup Success Rate</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-value">{{ data.rrc_reject }}</div>
                    <div class="kpi-label">RRC Connection Reject</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-value">{{ data.rrc_release }}</div>
                    <div class="kpi-label">RRC Connection Release</div>
                </div>
            </div>
            
            <div class="grid-2">
                <div class="card">
                    <h3>Luong thiet lap RRC</h3>
                    <table>
                        <thead><tr><th>Buoc</th><th>Ban tin</th><th>So luong</th></tr></thead>
                        <tbody>
                            <tr><td>1</td><td>RRC Connection Request (UE→eNB)</td><td>{{ data.rrc_req }}</td></tr>
                            <tr><td>2</td><td>Security Mode Command (eNB→UE)</td><td>{{ data.rrc_setup }}</td></tr>
                            <tr><td>3</td><td>Security Mode Complete (UE→eNB)</td><td>{{ data.rrc_succ }}</td></tr>
                            <tr><td>4</td><td>RRC Connection Reject (eNB→UE)</td><td>{{ data.rrc_reject }}</td></tr>
                            <tr><td>5</td><td>RRC Reconfiguration (eNB→UE)</td><td>{{ data.rrc_reconfig }}</td></tr>
                            <tr><td>6</td><td>RRC Reconfig Complete (UE→eNB)</td><td>{{ data.rrc_reconfig_cpl }}</td></tr>
                            <tr><td>7</td><td>RRC Connection Release (eNB→UE)</td><td>{{ data.rrc_release }}</td></tr>
                        </tbody>
                    </table>
                </div>
                <div class="card">
                    <h3>RRC Message Flow</h3>
                    <div class="chart-container">
                        <canvas id="rrcFlowChart"></canvas>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- S1AP TAB -->
        <div id="tab-s1ap" class="tab-content">
            <div class="grid-4" style="margin-bottom: 20px;">
                <div class="kpi-card {{ 'kpi-good' if data.s1_sr >= 95 else 'kpi-bad' }}">
                    <div class="kpi-value">{{ data.s1_sr }}%</div>
                    <div class="kpi-label">S1 Setup SR</div>
                </div>
                <div class="kpi-card {{ 'kpi-good' if data.erab_sr >= 95 else 'kpi-bad' }}">
                    <div class="kpi-value">{{ data.erab_sr }}%</div>
                    <div class="kpi-label">E-RAB Setup SR</div>
                </div>
                <div class="kpi-card {{ 'kpi-good' if data.ho_sr >= 90 else 'kpi-bad' }}">
                    <div class="kpi-value">{{ data.ho_sr }}%</div>
                    <div class="kpi-label">Handover SR</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-value">{{ data.ue_ctx_rel }}</div>
                    <div class="kpi-label">UE Context Release</div>
                </div>
            </div>
            
            <div class="grid-2">
                <div class="card">
                    <h3>S1AP Messages</h3>
                    <table>
                        <thead><tr><th>Ban tin</th><th>So luong</th></tr></thead>
                        <tbody>
                            <tr><td>Initial Context Setup Req</td><td>{{ data.s1_req }}</td></tr>
                            <tr><td>Initial Context Setup Resp</td><td>{{ data.s1_succ }}</td></tr>
                            <tr><td>Handover Required</td><td>{{ data.ho_req }}</td></tr>
                            <tr><td>Handover Command</td><td>{{ data.ho_cmd }}</td></tr>
                            <tr><td>UE Context Release Cmd</td><td>{{ data.ue_ctx_rel }}</td></tr>
                            <tr><td>UE Context Release Complete</td><td>{{ data.ue_ctx_cpl }}</td></tr>
                        </tbody>
                    </table>
                </div>
                <div class="card">
                    <h3>E-RAB Messages</h3>
                    <table>
                        <thead><tr><th>Ban tin</th><th>So luong</th></tr></thead>
                        <tbody>
                            <tr><td>E-RAB Setup Request</td><td>{{ data.erab_req }}</td></tr>
                            <tr><td>E-RAB Setup Response</td><td>{{ data.erab_succ }}</td></tr>
                            <tr><td>E-RAB Modify Request</td><td>{{ data.erab_mod_req }}</td></tr>
                            <tr><td>E-RAB Modify Response</td><td>{{ data.erab_mod_resp }}</td></tr>
                            <tr><td>E-RAB Release Command</td><td>{{ data.erab_rel_cmd }}</td></tr>
                            <tr><td>E-RAB Release Response</td><td>{{ data.erab_rel_resp }}</td></tr>
                        </tbody>
                    </table>
                </div>
            </div>
            
            <div class="card">
                <h3>So sanh Request vs Response</h3>
                <div class="chart-container">
                    <canvas id="s1CompareChart"></canvas>
                </div>
            </div>
        </div>
        
        <!-- NAS TAB -->
        <div id="tab-nas" class="tab-content">
            <div class="grid-3" style="margin-bottom: 20px;">
                <div class="kpi-card {{ 'kpi-good' if data.nas_sr >= 95 else 'kpi-bad' }}">
                    <div class="kpi-value">{{ data.nas_sr }}%</div>
                    <div class="kpi-label">NAS Attach SR</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-value">{{ data.nas_attach_req }}</div>
                    <div class="kpi-label">Attach Request</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-value">{{ data.nas_svc_req }}</div>
                    <div class="kpi-label">Service Request</div>
                </div>
            </div>
            <div class="card">
                <h3>NAS Message Distribution</h3>
                <table>
                    <thead><tr><th>Ban tin NAS</th><th>So luong</th><th>Ty le</th></tr></thead>
                    <tbody>
                    {% for msg in data.nas_messages %}
                    <tr>
                        <td>{{ msg.name }}</td>
                        <td>{{ msg.count }}</td>
                        <td><span class="badge badge-blue">{{ msg.pct }}%</span></td>
                    </tr>
                    {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
        
        <!-- CELLS TAB -->
        <div id="tab-cells" class="tab-content">
            <div class="card">
                <h3>Thong ke theo Cell/Sector ({{ data.num_cells }} cells)</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Cell ID</th><th>Tong ban tin</th>
                            <th>RRC Attempt</th><th>RRC Success</th>
                            <th>S1 Attempt</th><th>S1 Success</th>
                            <th>NAS Attach</th><th>NAS Accept</th>
                        </tr>
                    </thead>
                    <tbody>
                    {% for cell in data.cell_stats %}
                    <tr>
                        <td>{{ cell.id }}</td>
                        <td>{{ cell.total }}</td>
                        <td>{{ cell.rrc_att }}</td>
                        <td>{{ cell.rrc_succ }}</td>
                        <td>{{ cell.s1_att }}</td>
                        <td>{{ cell.s1_succ }}</td>
                        <td>{{ cell.nas_att }}</td>
                        <td>{{ cell.nas_acc }}</td>
                    </tr>
                    {% endfor %}
                    </tbody>
                </table>
            </div>
            <div class="card">
                <h3>Phan bo ban tin theo cell</h3>
                <div class="chart-container">
                    <canvas id="cellDistChart"></canvas>
                </div>
            </div>
        </div>
        
        <!-- FAILURES TAB -->
        <div id="tab-failures" class="tab-content">
            <div class="card">
                <h3>Cac loi thiet lap (Setup Failures)</h3>
                {% if data.failures %}
                {% for f in data.failures %}
                <div class="failure-box">
                    <strong>{{ f.type }}</strong> | Cell: {{ f.cell }} | {{ f.time }}<br>
                    {{ f.details }}
                </div>
                {% endfor %}
                {% else %}
                <div class="success-box">Khong phat hien loi thiet lap nao.</div>
                {% endif %}
            </div>
            
            <div class="card">
                <h3>Phat hien Drop</h3>
                {% if data.drops %}
                {% for d in data.drops %}
                <div class="failure-box">
                    <strong>{{ d.type }}</strong>: {{ d.count }} lan<br>
                    {{ d.details }}
                </div>
                {% endfor %}
                {% else %}
                <div class="success-box">Khong phat hien drop bat thuong.</div>
                {% endif %}
            </div>
            
            <div class="card">
                <h3>De xuat toi uu</h3>
                {% for s in data.suggestions %}
                <div class="suggestion-box">{{ s }}</div>
                {% endfor %}
            </div>
        </div>
        
        <!-- ALL MESSAGES TAB -->
        <div id="tab-messages" class="tab-content">
            <div class="card">
                <h3>Danh sach ban tin ({{ data.total_records }} ban tin, hien thi toi da 500)</h3>
                <table>
                    <thead>
                        <tr>
                            <th>STT</th><th>Thoi gian</th><th>Huong</th>
                            <th>Loai</th><th>Ban tin</th><th>Cell</th>
                        </tr>
                    </thead>
                    <tbody>
                    {% for msg in data.all_messages %}
                    <tr>
                        <td>{{ loop.index }}</td>
                        <td>{{ msg.time }}</td>
                        <td><span class="badge {{ 'badge-green' if msg.dir == 'DL' else 'badge-orange' }}">{{ msg.dir }}</span></td>
                        <td><span class="badge badge-blue">{{ msg.cat }}</span></td>
                        <td>{{ msg.type }}</td>
                        <td>{{ msg.cell }}</td>
                    </tr>
                    {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
    
    <script>
    function showTab(tabName) {
        document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
        document.querySelectorAll('.nav-tab').forEach(el => el.classList.remove('active'));
        document.getElementById('tab-' + tabName).classList.add('active');
        event.target.classList.add('active');
    }
    
    // Category Pie Chart
    const catCtx = document.getElementById('catPieChart').getContext('2d');
    new Chart(catCtx, {
        type: 'doughnut',
        data: {
            labels: {{ data.cat_labels | tojson }},
            datasets: [{
                data: {{ data.cat_values | tojson }},
                backgroundColor: ['#1a237e', '#283593', '#3949ab', '#5c6bc0', '#7986cb', '#9fa8da']
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { position: 'right' } }
        }
    });
    
    // Timeline Chart
    const tlCtx = document.getElementById('timelineChart').getContext('2d');
    new Chart(tlCtx, {
        type: 'line',
        data: {
            labels: {{ data.timeline_labels | tojson }},
            datasets: [{
                label: 'Tong ban tin/phut',
                data: {{ data.timeline_values | tojson }},
                borderColor: '#1a237e', backgroundColor: 'rgba(26,35,126,0.1)',
                fill: true, tension: 0.3
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            scales: {
                x: { title: { display: true, text: 'Thoi gian (HH:MM)' } },
                y: { title: { display: true, text: 'So ban tin' }, beginAtZero: true }
            }
        }
    });
    
    // RRC Flow Chart
    const rrcCtx = document.getElementById('rrcFlowChart').getContext('2d');
    new Chart(rrcCtx, {
        type: 'bar',
        data: {
            labels: ['Conn Request', 'SecMode Cmd', 'SecMode Cpl', 'Conn Reject', 'Reconfig', 'Reconfig Cpl', 'Release'],
            datasets: [{
                label: 'So luong',
                data: [{{ data.rrc_req }}, {{ data.rrc_setup }}, {{ data.rrc_succ }},
                       {{ data.rrc_reject }}, {{ data.rrc_reconfig }}, {{ data.rrc_reconfig_cpl }}, {{ data.rrc_release }}],
                backgroundColor: ['#1a237e', '#283593', '#4caf50', '#f44336', '#ff9800', '#8bc34a', '#9c27b0']
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true } }
        }
    });
    
    // S1AP Compare Chart
    const s1Ctx = document.getElementById('s1CompareChart').getContext('2d');
    new Chart(s1Ctx, {
        type: 'bar',
        data: {
            labels: ['S1 Init Ctx Setup', 'E-RAB Setup', 'E-RAB Modify', 'Handover'],
            datasets: [
                {
                    label: 'Request', data: [{{ data.s1_req }}, {{ data.erab_req }}, {{ data.erab_mod_req }}, {{ data.ho_req }}],
                    backgroundColor: '#1a237e'
                },
                {
                    label: 'Response', data: [{{ data.s1_succ }}, {{ data.erab_succ }}, {{ data.erab_mod_resp }}, {{ data.ho_cmd }}],
                    backgroundColor: '#4caf50'
                }
            ]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            scales: { y: { beginAtZero: true } }
        }
    });
    
    // Cell Distribution Chart
    const cellCtx = document.getElementById('cellDistChart').getContext('2d');
    new Chart(cellCtx, {
        type: 'bar',
        data: {
            labels: {{ data.cell_labels | tojson }},
            datasets: [{
                label: 'So ban tin',
                data: {{ data.cell_values | tojson }},
                backgroundColor: '#283593'
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { title: { display: true, text: 'Cell ID' } },
                y: { title: { display: true, text: 'So ban tin' }, beginAtZero: true }
            }
        }
    });
    </script>
</body>
</html>
"""


def prepare_template_data(result: AnalysisResult, parsed_file: LcbinFile) -> dict:
    """Prepare data dict for template rendering."""
    data = {}

    # File info
    data['filename'] = result.filename
    data['file_size_mb'] = f'{result.file_size / 1024 / 1024:.2f}'
    data['enb_id'] = result.enb_id
    data['start_time'] = result.start_time.strftime('%Y-%m-%d %H:%M:%S UTC') if result.start_time else 'N/A'
    data['end_time'] = result.end_time.strftime('%Y-%m-%d %H:%M:%S UTC') if result.end_time else 'N/A'
    data['duration'] = f'{result.duration_seconds:.0f}s ({result.duration_seconds/60:.1f} phut)'
    data['total_records'] = result.total_records
    data['total_chunks'] = result.total_chunks
    data['num_cells'] = len(result.unique_cells)

    # KPIs
    data['rrc_sr'] = round(result.rrc_setup_success_rate, 1)
    data['rrc_req'] = result.rrc_connection_request
    data['rrc_setup'] = result.rrc_connection_setup
    data['rrc_succ'] = result.rrc_connection_setup_complete
    data['rrc_reject'] = result.rrc_connection_reject
    data['rrc_reconfig'] = result.rrc_connection_reconfiguration
    data['rrc_reconfig_cpl'] = result.rrc_connection_reconfig_complete
    data['rrc_release'] = result.rrc_connection_release

    data['s1_sr'] = round(result.s1_setup_success_rate, 1)
    data['s1_req'] = result.s1_initial_context_setup_request
    data['s1_succ'] = result.s1_initial_context_setup_response

    data['erab_sr'] = round(result.erab_setup_success_rate, 1)
    data['erab_req'] = result.erab_setup_request
    data['erab_succ'] = result.erab_setup_response
    data['erab_mod_req'] = result.erab_modify_request
    data['erab_mod_resp'] = result.erab_modify_response
    data['erab_rel_cmd'] = result.erab_release_command
    data['erab_rel_resp'] = result.erab_release_response

    data['ho_sr'] = round(result.handover_success_rate, 1)
    data['ho_req'] = result.handover_required
    data['ho_cmd'] = result.handover_command

    data['ue_ctx_rel'] = result.ue_context_release_command
    data['ue_ctx_cpl'] = result.ue_context_release_complete

    data['nas_sr'] = round(result.nas_attach_success_rate, 1)
    data['nas_attach_req'] = result.nas_attach_request
    data['nas_svc_req'] = result.nas_service_request

    # Category chart data
    data['cat_labels'] = list(result.message_category_counts.keys())
    data['cat_values'] = list(result.message_category_counts.values())

    # Timeline data
    sorted_ts = sorted(result.time_series.items())
    data['timeline_labels'] = [t[0] for t in sorted_ts]
    data['timeline_values'] = [t[1].get('Total', 0) for t in sorted_ts]

    # Top messages
    total = sum(result.message_type_counts.values()) or 1
    data['top_messages'] = [
        {'name': k, 'count': v, 'pct': f'{v/total*100:.1f}'}
        for k, v in sorted(result.message_type_counts.items(), key=lambda x: -x[1])[:15]
    ]

    # NAS messages
    nas_total = sum(v for k, v in result.message_type_counts.items() if 'NAS' in k) or 1
    data['nas_messages'] = [
        {'name': k, 'count': v, 'pct': f'{v/nas_total*100:.1f}'}
        for k, v in sorted(result.message_type_counts.items(), key=lambda x: -x[1])
        if 'NAS' in k
    ]

    # Cell stats
    cell_stats_list = []
    for cid in sorted(result.cell_stats.keys()):
        cs = result.cell_stats[cid]
        cell_stats_list.append({
            'id': f'0x{cid:04x}',
            'total': cs.total_messages,
            'rrc_att': cs.rrc_setup_attempt,
            'rrc_succ': cs.rrc_setup_success,
            's1_att': cs.s1_setup_attempt,
            's1_succ': cs.s1_setup_success,
            'nas_att': cs.nas_attach_request,
            'nas_acc': cs.nas_attach_accept,
        })
    data['cell_stats'] = cell_stats_list

    # Cell chart
    top_cells = sorted(result.cell_stats.items(), key=lambda x: -x[1].total_messages)[:20]
    data['cell_labels'] = [f'0x{c[0]:04x}' for c in top_cells]
    data['cell_values'] = [c[1].total_messages for c in top_cells]

    # Failures and drops
    data['failures'] = result.failures
    data['drops'] = result.drops

    # Suggestions
    suggestions = []
    if result.rrc_setup_success_rate < 95 and result.rrc_connection_request > 0:
        suggestions.append(
            f'RRC Setup SR = {result.rrc_setup_success_rate:.1f}% (thap hon 95%): '
            f'Kiem tra nhieu, cong suat phat, overload. Tang cong suat PDCCH, kiem tra RSRP/RSRQ vung phu.')
    if result.s1_setup_success_rate < 95 and result.s1_initial_context_setup_request > 0:
        suggestions.append(
            f'S1 Setup SR = {result.s1_setup_success_rate:.1f}% (thap hon 95%): '
            f'Kiem tra ket noi S1 toi MME, thong luong backhaul.')
    if result.erab_setup_success_rate < 95 and result.erab_setup_request > 0:
        suggestions.append(
            f'E-RAB Setup SR = {result.erab_setup_success_rate:.1f}% (thap hon 95%): '
            f'Kiem tra tai nguyen PRB, cau hinh QCI, admission control.')
    if result.handover_success_rate < 90 and result.handover_required > 0:
        suggestions.append(
            f'Handover SR = {result.handover_success_rate:.1f}% (thap hon 90%): '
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
        suggestions.append('Tat ca cac chi so KPI deu tot. Tiep tuc giam sat thuong xuyen.')
    data['suggestions'] = suggestions

    # All messages (limited to 500)
    data['all_messages'] = [
        {
            'time': r.timestamp.strftime('%H:%M:%S'),
            'dir': r.direction,
            'cat': r.message_category,
            'type': r.message_type,
            'cell': f'0x{r.cell_sector_id:04x}',
        }
        for r in parsed_file.records[:500]
    ]

    return data


@app.route('/')
def index():
    global current_result, current_parsed
    if current_result is None:
        return "Chua co du lieu. Hay chay tool voi file .lcbin truoc.", 400
    data = prepare_template_data(current_result, current_parsed)
    return render_template_string(DASHBOARD_HTML, data=data)


@app.route('/download_excel')
def download_excel():
    global excel_path
    if excel_path and os.path.exists(excel_path):
        return send_file(excel_path, as_attachment=True,
                         download_name='LTE_Log_Analysis_Report.xlsx')
    return "Chua tao bao cao Excel.", 404


@app.route('/api/data')
def api_data():
    global current_result
    if current_result is None:
        return jsonify({'error': 'No data'}), 400
    return jsonify({
        'total_records': current_result.total_records,
        'rrc_setup_sr': current_result.rrc_setup_success_rate,
        's1_setup_sr': current_result.s1_setup_success_rate,
        'erab_setup_sr': current_result.erab_setup_success_rate,
        'message_types': current_result.message_type_counts,
    })


def run_dashboard(lcbin_path: str, host='0.0.0.0', port=5000):
    """Parse file, analyze, generate Excel, and start dashboard."""
    global current_result, current_parsed, excel_path

    print(f"[*] Parsing file: {lcbin_path}")
    current_parsed = parse_lcbin(lcbin_path)
    print(f"[*] Parsed {len(current_parsed.records)} records from {len(current_parsed.chunks)} chunks")

    print(f"[*] Analyzing...")
    current_result = analyze_lcbin(current_parsed)
    print(f"[*] Analysis complete.")

    # Generate Excel
    excel_path = '/tmp/LTE_Log_Analysis_Report.xlsx'
    print(f"[*] Generating Excel report: {excel_path}")
    generate_excel_report(current_parsed, current_result, excel_path)
    print(f"[*] Excel report generated.")

    print(f"\n{'='*60}")
    print(f"  LTE Log Analyzer Dashboard")
    print(f"  URL: http://localhost:{port}")
    print(f"  Excel: {excel_path}")
    print(f"{'='*60}\n")

    app.run(host=host, port=port, debug=False)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python dashboard.py <path_to_lcbin_file>")
        sys.exit(1)

    lcbin_path = sys.argv[1]
    if not os.path.exists(lcbin_path):
        print(f"File not found: {lcbin_path}")
        sys.exit(1)

    run_dashboard(lcbin_path)
