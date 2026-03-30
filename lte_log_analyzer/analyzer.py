"""
LTE Log Analyzer - Statistics and KPI calculation module.
Analyzes parsed .lcbin records to extract network KPIs.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import datetime

from lcbin_parser import LcbinFile, LcbinRecord


@dataclass
class CellStats:
    """Statistics for a specific cell/sector."""
    cell_id: int
    total_messages: int = 0
    rrc_setup_attempt: int = 0
    rrc_setup_success: int = 0
    rrc_setup_fail: int = 0
    rrc_release: int = 0
    s1_setup_attempt: int = 0
    s1_setup_success: int = 0
    s1_setup_fail: int = 0
    erab_setup_attempt: int = 0
    erab_setup_success: int = 0
    erab_setup_fail: int = 0
    handover_attempt: int = 0
    handover_success: int = 0
    nas_attach_request: int = 0
    nas_attach_accept: int = 0
    nas_service_request: int = 0


@dataclass
class AnalysisResult:
    """Complete analysis results."""
    # File info
    filename: str = ""
    file_size: int = 0
    enb_id: int = 0
    start_time: Optional[datetime.datetime] = None
    end_time: Optional[datetime.datetime] = None
    duration_seconds: float = 0

    # Total counts
    total_records: int = 0
    total_chunks: int = 0

    # Message type distribution
    message_type_counts: Dict[str, int] = field(default_factory=dict)
    message_category_counts: Dict[str, int] = field(default_factory=dict)
    direction_counts: Dict[str, int] = field(default_factory=dict)

    # RRC KPIs
    rrc_connection_request: int = 0
    rrc_connection_setup: int = 0  # SecurityModeCommand as proxy
    rrc_connection_setup_complete: int = 0  # SecurityModeComplete as proxy
    rrc_connection_reject: int = 0
    rrc_connection_reconfiguration: int = 0
    rrc_connection_reconfig_complete: int = 0
    rrc_connection_release: int = 0
    rrc_setup_success_rate: float = 0.0

    # S1AP KPIs
    s1_initial_context_setup_request: int = 0
    s1_initial_context_setup_response: int = 0
    s1_setup_success_rate: float = 0.0

    # E-RAB KPIs
    erab_setup_request: int = 0
    erab_setup_response: int = 0
    erab_modify_request: int = 0
    erab_modify_response: int = 0
    erab_release_command: int = 0
    erab_release_response: int = 0
    erab_setup_success_rate: float = 0.0

    # NAS KPIs
    nas_attach_request: int = 0
    nas_attach_accept: int = 0
    nas_service_request: int = 0
    nas_attach_success_rate: float = 0.0

    # Handover KPIs
    handover_required: int = 0
    handover_request: int = 0
    handover_request_ack: int = 0
    handover_command: int = 0
    handover_success_rate: float = 0.0

    # UE Context
    ue_context_release_command: int = 0
    ue_context_release_complete: int = 0

    # Cell-level stats
    cell_stats: Dict[int, CellStats] = field(default_factory=dict)

    # Time-series data (per-minute)
    time_series: Dict[str, Dict[str, int]] = field(default_factory=dict)

    # Unique cells/sectors
    unique_cells: List[int] = field(default_factory=list)

    # RSRP/RSRQ data extracted from measurement records
    rsrp_values: List[Dict[str, Any]] = field(default_factory=list)
    rsrq_values: List[Dict[str, Any]] = field(default_factory=list)

    # Failure/Drop analysis
    failures: List[Dict[str, Any]] = field(default_factory=list)
    drops: List[Dict[str, Any]] = field(default_factory=list)


def extract_measurement_data(record: LcbinRecord) -> Dict[str, Any]:
    """Try to extract RSRP/RSRQ from measurement-related records."""
    result = {}
    payload = record.payload

    if len(payload) < 10:
        return result

    # In Nokia EMIL, measurement data within UL-DCCH and specific event records
    # may contain RSRP/RSRQ values encoded in fixed positions
    # The payload structure varies by message type

    if record.event_id in (0x102e, 0x102f):
        # UL/DL DCCH messages may contain measurement reports
        # Try to find RSRP/RSRQ patterns in the payload
        # RSRP range: 0-97 (mapped to -140 to -44 dBm)
        # RSRQ range: 0-34 (mapped to -19.5 to -3 dB)

        # Look for patterns in fixed positions typical for Nokia EMIL
        if len(payload) >= 16:
            # Check bytes that commonly hold measurement values
            for i in range(0, min(len(payload) - 2, 30)):
                val1 = payload[i]
                val2 = payload[i + 1]
                # RSRP typically in range 20-90 (common indoor/outdoor values)
                # RSRQ typically in range 5-30
                if 15 <= val1 <= 97 and 3 <= val2 <= 34:
                    # Possible RSRP/RSRQ pair
                    rsrp_dbm = val1 - 140
                    rsrq_db = (val2 - 40) / 2
                    if -120 <= rsrp_dbm <= -50 and -15 <= rsrq_db <= -3:
                        result['rsrp_raw'] = val1
                        result['rsrq_raw'] = val2
                        result['rsrp_dbm'] = rsrp_dbm
                        result['rsrq_db'] = rsrq_db
                        result['payload_offset'] = i
                        break

    return result


def analyze_lcbin(parsed_file: LcbinFile) -> AnalysisResult:
    """Analyze parsed .lcbin file and compute KPIs."""
    result = AnalysisResult()

    # File info
    result.filename = parsed_file.filename
    result.file_size = parsed_file.file_size
    result.enb_id = parsed_file.enb_id
    result.start_time = parsed_file.start_time
    result.end_time = parsed_file.end_time
    result.total_records = len(parsed_file.records)
    result.total_chunks = len(parsed_file.chunks)

    if result.start_time and result.end_time:
        result.duration_seconds = (result.end_time - result.start_time).total_seconds()

    # Count message types
    msg_type_counter = Counter()
    msg_cat_counter = Counter()
    dir_counter = Counter()
    cell_set = set()
    time_series = defaultdict(lambda: defaultdict(int))

    for rec in parsed_file.records:
        msg_type_counter[rec.message_type] += 1
        msg_cat_counter[rec.message_category] += 1
        dir_counter[rec.direction] += 1
        cell_set.add(rec.cell_sector_id)

        # Time-series (per-minute buckets)
        minute_key = rec.timestamp.strftime("%H:%M")
        time_series[minute_key][rec.message_category] += 1
        time_series[minute_key]["Total"] += 1

        # Cell-level stats
        cell_id = rec.cell_sector_id
        if cell_id not in result.cell_stats:
            result.cell_stats[cell_id] = CellStats(cell_id=cell_id)
        cs = result.cell_stats[cell_id]
        cs.total_messages += 1

        # Classify and count specific message types
        mt = rec.message_type

        # RRC
        if mt == "RRCConnectionRequest":
            result.rrc_connection_request += 1
            cs.rrc_setup_attempt += 1
        elif mt == "SecurityModeCommand":
            result.rrc_connection_setup += 1
        elif mt == "SecurityModeComplete":
            result.rrc_connection_setup_complete += 1
            cs.rrc_setup_success += 1
        elif mt == "RRCConnectionReject":
            result.rrc_connection_reject += 1
            cs.rrc_setup_fail += 1
            # Only keep first 50 individual reject records for detail view
            if len([f for f in result.failures if f['type'] == 'RRC Connection Reject']) < 50:
                result.failures.append({
                    'time': rec.timestamp.strftime("%H:%M:%S"),
                    'type': 'RRC Connection Reject',
                    'cell': f"0x{cell_id:04x}",
                    'direction': rec.direction,
                    'details': f"RRC Connection Rejected at cell sector 0x{cell_id:04x}"
                })
        elif mt == "RRCConnectionReconfiguration":
            result.rrc_connection_reconfiguration += 1
        elif mt == "RRCConnectionReconfigurationComplete":
            result.rrc_connection_reconfig_complete += 1
        elif mt == "RRCConnectionRelease":
            result.rrc_connection_release += 1
            cs.rrc_release += 1

        # S1AP
        elif mt == "S1AP-InitialContextSetupRequest":
            result.s1_initial_context_setup_request += 1
            cs.s1_setup_attempt += 1
        elif mt == "S1AP-InitialContextSetupResponse":
            result.s1_initial_context_setup_response += 1
            cs.s1_setup_success += 1

        # E-RAB (0x01ff sub_type mappings)
        elif mt == "S1AP-E-RABSetupRequest":
            result.erab_setup_request += 1
            cs.erab_setup_attempt += 1
        elif mt == "S1AP-E-RABSetupResponse":
            result.erab_setup_response += 1
            cs.erab_setup_success += 1
        elif mt == "S1AP-E-RABModifyRequest":
            result.erab_modify_request += 1
        elif mt == "S1AP-E-RABModifyResponse":
            result.erab_modify_response += 1
        elif mt in ("S1AP-E-RABReleaseCommand", "S1AP-E-RABReleaseCommand-Alt"):
            result.erab_release_command += 1
        elif mt in ("S1AP-E-RABReleaseResponse", "S1AP-E-RABReleaseResponse-Alt"):
            result.erab_release_response += 1
        elif mt == "S1AP-E-RABModifyRequest-Alt":
            result.erab_modify_request += 1

        # NAS
        elif mt == "NAS-AttachRequest":
            result.nas_attach_request += 1
            cs.nas_attach_request += 1
        elif mt == "NAS-AttachAccept":
            result.nas_attach_accept += 1
            cs.nas_attach_accept += 1
        elif mt == "NAS-ServiceRequest":
            result.nas_service_request += 1
            cs.nas_service_request += 1

        # Handover
        elif mt == "S1AP-HandoverRequired":
            result.handover_required += 1
            cs.handover_attempt += 1
        elif mt == "S1AP-HandoverRequest":
            result.handover_request += 1
        elif mt == "S1AP-HandoverRequestAck":
            result.handover_request_ack += 1
        elif mt == "S1AP-HandoverCommand":
            result.handover_command += 1
            cs.handover_success += 1

        # UE Context
        elif mt == "S1AP-UEContextReleaseCommand":
            result.ue_context_release_command += 1
        elif mt == "S1AP-UEContextReleaseComplete":
            result.ue_context_release_complete += 1

        # Try to extract measurement data
        meas = extract_measurement_data(rec)
        if meas:
            meas['time'] = rec.timestamp.strftime("%H:%M:%S")
            meas['cell'] = f"0x{cell_id:04x}"
            if 'rsrp_dbm' in meas:
                result.rsrp_values.append(meas)
            if 'rsrq_db' in meas:
                result.rsrq_values.append(meas)

    result.message_type_counts = dict(msg_type_counter.most_common())
    result.message_category_counts = dict(msg_cat_counter.most_common())
    result.direction_counts = dict(dir_counter)
    result.unique_cells = sorted(cell_set)
    result.time_series = dict(time_series)

    # Calculate success rates
    if result.rrc_connection_request > 0:
        # RRC Setup SR = (Setup Complete / Request) * 100
        result.rrc_setup_success_rate = (
            result.rrc_connection_setup_complete / result.rrc_connection_request * 100
        )

    if result.s1_initial_context_setup_request > 0:
        result.s1_setup_success_rate = (
            result.s1_initial_context_setup_response / result.s1_initial_context_setup_request * 100
        )

    if result.erab_setup_request > 0:
        result.erab_setup_success_rate = (
            result.erab_setup_response / result.erab_setup_request * 100
        )

    if result.nas_attach_request > 0:
        result.nas_attach_success_rate = (
            result.nas_attach_accept / result.nas_attach_request * 100
        )

    # Handover SR: use request/ack if available, else required/command
    if result.handover_request > 0:
        result.handover_success_rate = (
            result.handover_request_ack / result.handover_request * 100
        )
    elif result.handover_required > 0:
        result.handover_success_rate = (
            result.handover_command / result.handover_required * 100
        )

    # Detect drops (RRC release without proper procedure)
    # A drop is indicated by UE Context Release without corresponding reconfiguration
    if result.ue_context_release_command > result.rrc_connection_release:
        drop_count = result.ue_context_release_command - result.rrc_connection_release
        result.drops.append({
            'type': 'Potential Call Drop',
            'count': drop_count,
            'details': f'UE Context Release ({result.ue_context_release_command}) > RRC Release ({result.rrc_connection_release})'
        })

    # Detect RRC setup failures
    rrc_fail = result.rrc_connection_request - result.rrc_connection_setup_complete
    if rrc_fail > 0:
        result.failures.append({
            'time': '-',
            'type': 'RRC Setup Failure (Summary)',
            'cell': 'All',
            'direction': '-',
            'details': f'{rrc_fail} RRC requests without setup complete ({result.rrc_connection_request} req, {result.rrc_connection_setup_complete} complete)'
        })

    # Detect S1 setup failures
    s1_fail = result.s1_initial_context_setup_request - result.s1_initial_context_setup_response
    if s1_fail > 0:
        result.failures.append({
            'time': '-',
            'type': 'S1 Initial Context Setup Failure',
            'cell': 'All',
            'direction': '-',
            'details': f'{s1_fail} S1 setup requests without response ({result.s1_initial_context_setup_request} req, {result.s1_initial_context_setup_response} resp)'
        })

    # Detect E-RAB setup failures
    erab_fail = result.erab_setup_request - result.erab_setup_response
    if erab_fail > 0:
        result.failures.append({
            'time': '-',
            'type': 'E-RAB Setup Failure',
            'cell': 'All',
            'direction': '-',
            'details': f'{erab_fail} E-RAB setup requests without response ({result.erab_setup_request} req, {result.erab_setup_response} resp)'
        })

    return result
