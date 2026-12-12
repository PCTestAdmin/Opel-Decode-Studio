"""Public, GUI-independent Python API for Opel Decode Studio.

Install the opel-decode-studio distribution. Import this module from scripts,
notebooks or other applications. Offline by default; live reads require an
explicit physical endpoint and confirmation. No coding or security access.
"""
from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal
from . import (binary, canlog, coding_database, customizer, diagnostics,
               ipc_config, ipc_live_baseline, ipc_research, multibrand,
               transport_uds, lighting, light_sequences, experience, innovation, monitor, dpf_pro)

API_VERSION = "1.0"
Report = dict[str, Any]
Backend = Literal["library", "kernel"]

__all__ = [
    "API_VERSION", "OpelIPC", "OpelLighting", "OpelExperience", "OpelInnovation", "OpelMonitor", "PhysicalEndpoint", "analyze_can",
    "analyze_diagnostics", "analyze_binary", "vehicle_profile", "models",
]

@dataclass(frozen=True)
class PhysicalEndpoint:
    """Independently documented physical SocketCAN endpoint (not a bus scan)."""
    interface: str
    rx: str
    tx: str

    def __post_init__(self):
        if not isinstance(self.interface, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", self.interface):
            raise ValueError("Invalid SocketCAN interface")
        a, b = customizer.can_id(self.rx), customizer.can_id(self.tx)
        if a == b or (a ^ b) & 0x80000000:
            raise ValueError("Distinct physical IDs with matching addressing format required")
        object.__setattr__(self, "rx", self.rx.upper())
        object.__setattr__(self, "tx", self.tx.upper())

    def as_dict(self) -> dict[str, str]:
        return {"interface": self.interface, "rx": self.rx, "tx": self.tx}


@dataclass(frozen=True)
class OpelIPC:
    """Research profile; choosing a profile does not identify a real vehicle."""
    profile: str = "Insignia A UDD"

    def __post_init__(self):
        coding_database.catalog(self.profile)

    def catalog(self) -> list[Report]:
        return coding_database.catalog(self.profile)

    def references(self) -> list[Report]:
        return deepcopy(list(ipc_config.REFERENCES))

    def import_identity(self, responses: str) -> Report:
        """Import recorded positive identity responses (no live vehicle I/O)."""
        return customizer.import_payloads(responses)

    def fingerprint(self, snapshot: Report) -> Report:
        """Compare observed identity bytes; not an authenticated firmware ID."""
        return ipc_config.fingerprint(snapshot)

    def inspect_xml(self, raw: bytes) -> Report:
        return ipc_config.inspect_definition(raw, self.profile)

    def inspect_recorded_xml(self, raw: bytes) -> Report:
        """Inspect named XML values; never treat them as authenticated readback."""
        return coding_database.inspect_xml(raw, self.profile)

    def compare_xml(self, before: bytes, after: bytes) -> Report:
        return coding_database.compare(before, after, self.profile)

    def adapter_references(self) -> list[Report]:
        return deepcopy(list(ipc_config.ADAPTERS))

    def import_rpos(self, raw: bytes) -> Report:
        return ipc_config.import_rpos(raw)

    def assess(self, xml: bytes, *, identity: Report | None = None,
               rpos: bytes | None = None, rpos_complete: bool = False,
               xml_id: str = "") -> Report:
        """Build compatibility evidence directly from source inputs.

        Identity must be an original identification or repeated-read baseline
        report, not a caller-supplied fingerprint. Computed defaults are never
        live values. Neither a matching declaration nor a hash enables writes.
        """
        if type(rpos_complete) is not bool:
            raise ValueError("rpos_complete must be boolean")
        if rpos_complete and rpos is None:
            raise ValueError("RPO completeness requires an RPO input")
        definition = self.inspect_xml(xml)
        fp = self.fingerprint(identity) if identity is not None else None
        codes = self.import_rpos(rpos) if rpos is not None else None
        return ipc_config.assess(self.profile, definition, fp, codes, rpos_complete, xml_id)

    def inspect_response(self, payload: str) -> Report:
        return coding_database.inspect_response(payload, self.profile)

    def recorded_blocks(self, alias: str, hardware: str, software: str,
                        payloads: list[str]) -> Report:
        return ipc_research.snapshot(self.profile, alias, hardware, software, payloads)

    def compare_recorded(self, before: Report, after: Report) -> Report:
        if before.get("profile") != self.profile or after.get("profile") != self.profile:
            raise ValueError("Recorded profile mismatch")
        return ipc_research.compare(before, after)

    def read_baseline(self, endpoint: PhysicalEndpoint, *, alias: str,
                      confirmed: bool = False, backend: Backend = "library") -> Report:
        """Experimental, repeated read only. Requires independently documented
        endpoint, DID support and safely parked vehicle, engine off.
        Does not verify adapter/ECU compatibility or provide a full backup.
        """
        if self.profile != "Insignia A UDD":
            raise ValueError("Live baseline restricted to the Insignia A UDD research profile")
        if confirmed is not True:
            raise PermissionError("Explicit confirmation of documented endpoint, DID support and parked vehicle required")
        if not isinstance(endpoint, PhysicalEndpoint):
            raise TypeError("Expected PhysicalEndpoint")
        if not isinstance(alias, str) or not 1 <= len(alias.strip()) <= 128 or len(alias) > 128 or any(ord(x) < 32 for x in alias):
            raise ValueError("Invalid private vehicle alias")
        if backend not in ("library", "kernel"):
            raise ValueError("Unknown diagnosis backend")
        opener = transport_uds.open_library_transport if backend == "library" else customizer.open_transport
        with opener(endpoint.interface, endpoint.rx, endpoint.tx) as transport:
            return ipc_live_baseline.acquire(transport, alias, endpoint.as_dict())

    def compare_baselines(self, before: Report, after: Report) -> Report:
        if self.profile != "Insignia A UDD":
            raise ValueError("Live baseline restricted to Insignia A UDD")
        return ipc_live_baseline.compare(before, after)


@dataclass(frozen=True)
class OpelLighting:
    """Documented factory menu workflow and non-executable light previews."""
    model: str = "Insignia A"

    def __post_init__(self):
        lighting.catalog(self.model)

    def catalog(self) -> list[Report]:
        return lighting.catalog(self.model)

    def observe(self, profile: Report, feature: str, value: str, choices: list[str], *, confirmed: bool = False) -> Report:
        if profile.get("model") != self.model:
            raise ValueError("Selected model differs from observation")
        return lighting.observe(profile, feature, value, choices, confirmed)

    def plan(self, before: Report, desired: str) -> Report:
        if before.get("profile", {}).get("model") != self.model:
            raise ValueError("Selected model differs from observation")
        return lighting.plan(before, desired)

    def compare(self, before: Report, after: Report, desired: str) -> Report:
        self.plan(before, desired)
        return lighting.compare(before, after, desired)

    def read_bcm_identity(self, endpoint: PhysicalEndpoint, *, confirmed: bool = False) -> Report:
        if self.model != "Insignia A":
            raise ValueError("Experimental identity path scoped to Insignia A")
        return lighting.bcm_identity(endpoint, confirmed)

    def sequence_preset(self, name: str) -> Report:
        return light_sequences.preset(name)

    def build_sequence(self, steps: list[Report], repeat: int = 1) -> Report:
        return light_sequences.build(steps, repeat)

    def verify_sequence(self, project: Report) -> Report:
        return light_sequences.verify(project)

    def sequence_timeline(self, project: Report) -> list[Report]:
        return light_sequences.timeline(project)

    def sample_sequence(self, project: Report, ms: int) -> Report:
        return light_sequences.sample(project, ms)

    def preview(self, frames: list[Report]) -> Report:
        return lighting.preview(frames)

    def sample(self, animation: Report, ms: float) -> Report:
        return lighting.sample(animation, ms)


class OpelExperience:
    """Offline experience projects; never an executable coding plan."""

    @staticmethod
    def build(profile: Report, mode: str, sequence: Report | None = None, trigger: str = "manual_preview", goals: list[str] | None = None) -> Report:
        return experience.build(profile, mode, sequence, trigger, goals)

    @staticmethod
    def verify(project: Report) -> Report:
        return experience.verify(project)

    @staticmethod
    def readiness(project: Report) -> Report:
        return experience.readiness(project)

    @staticmethod
    def capability_catalog(profile: Report) -> list[Report]:
        return experience.capability_catalog(profile)

    @staticmethod
    def from_tracks(tracks: dict[str, list[bool]], slot_ms: int = 500, repeat: int = 1) -> Report:
        return experience.from_tracks(tracks, slot_ms, repeat)


class OpelInnovation:
    """Research reports and offline scenario checks."""

    passport = staticmethod(innovation.passport)
    verify_passport = staticmethod(innovation.verify_passport)
    compare_passports = staticmethod(innovation.compare_passports)
    detective = staticmethod(innovation.detective)
    scenario = staticmethod(innovation.scenario)


class OpelMonitor:
    """Independent standard diagnostics and evidence-based HMI/service workflows."""

    catalog = staticmethod(monitor.catalog)
    decode_dpf = staticmethod(monitor.decode_dpf)
    read_dpf = staticmethod(monitor.read_dpf)
    module_report = staticmethod(monitor.module_report)
    read_module_dtc = staticmethod(monitor.read_module_dtc)
    hmi_plan = staticmethod(monitor.hmi_plan)
    oil_service = staticmethod(monitor.oil_service)
    record_dpf_ble = staticmethod(dpf_pro.record_ble)
    analyze_dpf_recording = staticmethod(dpf_pro.analyze)
    verify_dpf_recording = staticmethod(dpf_pro.verify)
    dpf_history = staticmethod(dpf_pro.history)
    decode_dpf_candidate = staticmethod(dpf_pro.decode_candidate)


def models() -> tuple[str, ...]:
    """Opel model names supported by the vehicle-profile catalogue."""
    return tuple(multibrand.MODELS)


def vehicle_profile(model: str, year: int, powertrain: str, alias: str,
                    *, endpoint: int = 0x7e0, rate: int = 500) -> Report:
    """Generic OBD profile; this is not an IPC addressing definition."""
    return multibrand.make_profile("Opel", model, year, powertrain, alias, endpoint, rate)


def analyze_can(log: str, *, dbc: str | None = None) -> Report:
    """Analyze recorded classic CAN traffic, optionally with an authorized DBC."""
    frames, errors, count = canlog.parse(log)
    result = {**canlog.statistics(frames), "parse_errors": errors, "parse_error_count": count}
    if dbc is not None:
        result["decoded"] = canlog.decode(frames, canlog.load_dbc(dbc))
    return result


def analyze_diagnostics(log: str) -> Report:
    return diagnostics.analyze_log(log)


def analyze_binary(data: bytes, *, block_size: int = 4096) -> Report:
    return binary.analyze(data, block_size)
