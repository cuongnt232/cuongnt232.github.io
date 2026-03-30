"""
Nokia EMIL LTE Cell Trace (.lcbin) Binary Parser
Parses the proprietary binary format and extracts all signaling messages.
"""

import struct
import datetime
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class LcbinRecord:
    """A single message record extracted from the .lcbin file."""
    offset: int
    length: int
    timestamp: datetime.datetime
    sub_timestamp: int  # sub-second precision
    cell_sector_id: int  # f1 - cell/sector/frequency identifier
    direction_iface: int  # f2 - direction + interface type
    event_id: int  # f3 - message/event type ID
    sub_type: int  # f4 - sub-type or additional flags
    enb_cell_bytes: bytes  # 4 bytes cell/eNB identifier
    payload: bytes  # remaining message payload

    # Derived fields
    direction: str = ""
    interface: str = ""
    message_type: str = ""
    message_category: str = ""
    enb_id: int = 0

    def __post_init__(self):
        self.direction = self._get_direction()
        self.interface = self._get_interface()
        self.message_type = self._get_message_type()
        self.message_category = self._get_message_category()
        if len(self.enb_cell_bytes) >= 3:
            self.enb_id = (self.enb_cell_bytes[0] << 16) | (self.enb_cell_bytes[1] << 8) | self.enb_cell_bytes[2]

    def _get_direction(self) -> str:
        """Determine UL/DL direction from f2 field."""
        byte_hi = (self.direction_iface >> 8) & 0xFF
        if byte_hi == 0x00:
            byte_lo = self.direction_iface & 0xFF
            if byte_lo & 0x80:
                return "UL"
            elif byte_lo & 0x40:
                return "DL"
        return "UL" if self.direction_iface & 0x0080 else "DL"

    def _get_interface(self) -> str:
        """Determine interface type from f2 field."""
        byte_lo = self.direction_iface & 0x07
        if byte_lo == 0x04:
            return "RRC"
        elif byte_lo == 0x01:
            return "S1AP"
        elif byte_lo == 0x02:
            return "S1AP"
        return f"IF-{byte_lo}"

    def _get_message_type(self) -> str:
        """Map event_id (f3) and sub_type (f4) to message type name."""
        # RRC messages (event_id 0x10xx)
        rrc_map = {
            0x1023: "RRCConnectionRequest",
            0x1024: "RRCConnectionSetup",
            0x1027: "SecurityModeCommand",
            0x1028: "SecurityModeComplete",
            0x1029: "RRCConnectionReject",
            0x102a: "RRCConnectionReconfiguration",
            0x102b: "RRCConnectionReconfigurationComplete",
            0x102c: "RRCConnectionRelease",
            0x102d: "UECapabilityEnquiry",
            0x102e: "RRC-UL-DCCH-Message",
            0x102f: "RRC-DL-DCCH-Message",
        }
        if self.event_id in rrc_map:
            return rrc_map[self.event_id]

        # S1AP messages (event_id 0x01ff) - eNB <-> MME procedures
        if self.event_id == 0x01ff:
            s1_sub_map = {
                0x0000: "S1AP-HandoverNotify",
                0x0003: "S1AP-InitialContextSetupRequest",
                0x0103: "S1AP-InitialContextSetupResponse",
                0x0005: "S1AP-E-RABSetupRequest",
                0x0105: "S1AP-E-RABSetupResponse",
                0x0006: "S1AP-E-RABModifyRequest",
                0x0106: "S1AP-E-RABModifyResponse",
                0x0007: "S1AP-E-RABReleaseCommand",
                0x0107: "S1AP-E-RABReleaseResponse",
                0x0008: "S1AP-E-RABReleaseIndication",
                0x0009: "S1AP-Paging",
                0x000c: "S1AP-PathSwitchRequest",
                0x0012: "S1AP-E-RABModificationIndication",
                0x0015: "S1AP-UEContextModificationRequest",
                0x0115: "S1AP-UEContextModificationResponse",
                0x0016: "S1AP-UEContextSuspendRequest",
                0x0017: "S1AP-E-RABReleaseCommand-Alt",
                0x0117: "S1AP-E-RABReleaseResponse-Alt",
                0x0018: "S1AP-UEContextResumeRequest",
                0x001f: "S1AP-UEContextReleaseCommand",
                0x0020: "S1AP-NASNonDeliveryIndication",
                0x0021: "S1AP-E-RABModifyRequest-Alt",
                0x0100: "S1AP-HandoverCommand",
                0x0109: "S1AP-UEContextReleaseComplete",
                0x0209: "S1AP-ErrorIndication",
            }
            if self.sub_type in s1_sub_map:
                return s1_sub_map[self.sub_type]
            return f"S1AP-Proc-0x{self.sub_type:04x}"

        # S1AP messages (event_id 0x02ff) - transport/management
        if self.event_id == 0x02ff:
            s1_sub_map2 = {
                0x0001: "S1AP-Reset",
                0x0004: "S1AP-DownlinkNASTransport",
                0x0005: "S1AP-UplinkNASTransport",
                0x0100: "S1AP-InitialUEMessage",
                0x001b: "S1AP-HandoverRequest",
                0x011b: "S1AP-HandoverRequestAck",
                0x021b: "S1AP-HandoverFailure",
                0x001c: "S1AP-HandoverCancel",
                0x001d: "S1AP-eNBStatusTransfer",
                0x011d: "S1AP-MMEStatusTransfer",
                0x001e: "S1AP-HandoverPreparationTransfer",
                0x011e: "S1AP-HandoverResourceAllocation",
                0x021e: "S1AP-HandoverCancelAck",
                0x001f: "S1AP-S1SetupResponse",
                0x011f: "S1AP-S1SetupFailure",
                0x0020: "S1AP-ENBConfigurationUpdate",
                0x0120: "S1AP-ENBConfigurationUpdateAck",
                0x0022: "S1AP-MMEConfigurationUpdate",
                0x0122: "S1AP-MMEConfigurationUpdateAck",
                0x0023: "S1AP-OverloadStart",
                0x0026: "S1AP-UECapabilityInfoIndication",
                0x2000: "S1AP-S1SetupRequest",
                0x2001: "S1AP-ENBConfigurationTransfer",
                0x200d: "S1AP-CellTrafficTrace",
                0x200e: "S1AP-LocationReport",
            }
            if self.sub_type in s1_sub_map2:
                return s1_sub_map2[self.sub_type]
            return f"S1AP-Mgmt-0x{self.sub_type:04x}"

        # NAS EMM/ESM messages (event_id 0x0406) - uplink NAS
        if self.event_id == 0x0406:
            nas_map = {
                0x0007: "NAS-AttachRequest",
                0x0107: "NAS-AttachAccept",
                0x000a: "NAS-DetachRequest",
                0x010a: "NAS-DetachAccept",
                0x0011: "NAS-ServiceRequest",
                0x0111: "NAS-IdentityResponse",
                0x0114: "NAS-AuthenticationResponse",
                0x0116: "NAS-SecurityModeComplete",
            }
            if self.sub_type in nas_map:
                return nas_map[self.sub_type]
            return f"NAS-UL-0x{self.sub_type:04x}"

        # NAS DL messages (event_id 0x0404)
        if self.event_id == 0x0404:
            nas_dl_map = {
                0x0007: "NAS-ESM-DL",
                0x000b: "NAS-EMM-SecurityModeCommand",
                0x000c: "NAS-EMM-DL",
                0x000d: "NAS-EMM-Information",
                0x0014: "NAS-AuthenticationRequest",
                0x0016: "NAS-IdentityRequest",
            }
            if self.sub_type in nas_dl_map:
                return nas_dl_map[self.sub_type]
            return f"NAS-DL-0x{self.sub_type:04x}"

        # NAS misc (event_id 0x0405)
        if self.event_id == 0x0405:
            return f"NAS-Misc-0x{self.sub_type:04x}"

        # NAS (event_id 0x0403)
        if self.event_id == 0x0403:
            nas_0403_map = {
                0x000a: "NAS-TAURequest",
                0x0209: "NAS-TAUComplete",
            }
            if self.sub_type in nas_0403_map:
                return nas_0403_map[self.sub_type]
            return f"NAS-Proc-0x{self.sub_type:04x}"

        # X2AP messages
        if self.event_id == 0x0184:
            return f"X2AP-Message-0x{self.sub_type:04x}"

        return f"Event-0x{self.event_id:04x}-0x{self.sub_type:04x}"

    def _get_message_category(self) -> str:
        """Classify message into high-level category."""
        mt = self.message_type
        if mt.startswith("RRC") or "DCCH" in mt or mt in (
            "SecurityModeCommand", "SecurityModeComplete",
            "UECapabilityEnquiry",
        ):
            return "RRC"
        elif mt.startswith("S1AP") or "E-RAB" in mt:
            return "S1AP"
        elif mt.startswith("NAS"):
            return "NAS"
        elif mt.startswith("X2AP"):
            return "X2AP"
        else:
            return "Other"


@dataclass
class LcbinChunk:
    """A chunk within the .lcbin file."""
    offset: int
    size: int
    version: int
    msg_type: int
    cell_id_1: int
    enb_id: int
    seq_num: int
    records: List[LcbinRecord] = field(default_factory=list)


@dataclass
class LcbinFile:
    """Parsed .lcbin file."""
    filename: str
    file_size: int
    chunks: List[LcbinChunk] = field(default_factory=list)
    records: List[LcbinRecord] = field(default_factory=list)
    enb_id: int = 0
    start_time: Optional[datetime.datetime] = None
    end_time: Optional[datetime.datetime] = None


def parse_lcbin(filepath: str) -> LcbinFile:
    """Parse a Nokia EMIL .lcbin file and return structured data."""
    import os

    with open(filepath, 'rb') as f:
        data = f.read()

    filename = os.path.basename(filepath)
    result = LcbinFile(filename=filename, file_size=len(data))

    pos = 0
    chunk_idx = 0

    while pos < len(data):
        if pos + 42 > len(data):
            break

        # Check magic bytes
        magic = struct.unpack('>I', data[pos:pos+4])[0]
        if magic != 0x0A0B0C0D:
            break

        chunk_size = struct.unpack('>I', data[pos+4:pos+8])[0]
        if chunk_size == 0 or pos + chunk_size > len(data):
            break

        # Small chunks (< 42 bytes) have no records, just skip them
        if chunk_size < 42:
            pos += chunk_size
            chunk_idx += 1
            continue

        # Parse chunk header
        version = struct.unpack('>H', data[pos+8:pos+10])[0]
        msg_type = struct.unpack('>H', data[pos+10:pos+12])[0]
        cell_id_1 = struct.unpack('>I', data[pos+12:pos+16])[0]
        enb_id = struct.unpack('>I', data[pos+16:pos+20])[0]
        seq_num = struct.unpack('>I', data[pos+20:pos+24])[0]

        chunk = LcbinChunk(
            offset=pos, size=chunk_size,
            version=version, msg_type=msg_type,
            cell_id_1=cell_id_1, enb_id=enb_id,
            seq_num=seq_num
        )

        if result.enb_id == 0:
            result.enb_id = enb_id

        # Parse records within chunk
        rec_pos = pos + 42
        while rec_pos + 4 <= pos + chunk_size:
            rec_total_len = struct.unpack('>I', data[rec_pos:rec_pos+4])[0]
            if rec_total_len < 12 or rec_pos + rec_total_len > pos + chunk_size:
                break

            rdata = data[rec_pos+4:rec_pos+rec_total_len]
            if len(rdata) >= 20:
                ts_val = struct.unpack('>I', rdata[0:4])[0]
                sub_ts = struct.unpack('>I', rdata[4:8])[0]
                f1 = struct.unpack('>H', rdata[8:10])[0]
                f2 = struct.unpack('>H', rdata[10:12])[0]
                f3 = struct.unpack('>H', rdata[12:14])[0]
                f4 = struct.unpack('>H', rdata[14:16])[0]
                enb_cell = rdata[16:20]
                payload = rdata[20:] if len(rdata) > 20 else b''

                try:
                    ts = datetime.datetime.fromtimestamp(ts_val, tz=datetime.timezone.utc)
                except (ValueError, OSError):
                    ts = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)

                record = LcbinRecord(
                    offset=rec_pos,
                    length=rec_total_len,
                    timestamp=ts,
                    sub_timestamp=sub_ts,
                    cell_sector_id=f1,
                    direction_iface=f2,
                    event_id=f3,
                    sub_type=f4,
                    enb_cell_bytes=enb_cell,
                    payload=payload
                )

                chunk.records.append(record)
                result.records.append(record)

            rec_pos += rec_total_len

        result.chunks.append(chunk)
        pos += chunk_size
        chunk_idx += 1

    # Set time range
    if result.records:
        result.start_time = min(r.timestamp for r in result.records)
        result.end_time = max(r.timestamp for r in result.records)

    return result
