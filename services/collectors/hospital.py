"""Lecture du contrat patient.quebec v1 et conservation du brut original."""
import gzip
import hashlib
import json
import os
import tempfile
import zlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StrictBool, ValidationError


Count = Annotated[int, Field(strict=True, ge=0)]
Measure = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class Reading(BaseModel):
    patients_present: Count | None = Field(alias="patientsTotal")
    patients_waiting: Count | None = Field(alias="patientsWaitingForPhysician")
    stretchers_functional: Count | None = Field(alias="functionalStretchers")
    occupied: Count | None = Field(alias="occupiedStretchers")
    occupancy_pct: Measure | None = Field(alias="occupancyPct")
    over24h: Count | None = Field(alias="patientsOver24h")
    over48h: Count | None = Field(alias="patientsOver48h")
    stay_stretcher_h: Measure | None = Field(alias="avgStayStretcherHours")
    stay_ambulatory_h: Measure | None = Field(alias="avgStayAmbulatoryHours")

    def flags(self):
        flags = ["provider_batch_time"]
        flags.extend(f"missing_{key}" for key, value in self.model_dump().items() if value is None)
        if self.stretchers_functional == 0:
            flags.append("zero_denominator")
        elif None not in (self.stretchers_functional, self.occupied, self.occupancy_pct):
            if abs(self.occupancy_pct - 100 * self.occupied / self.stretchers_functional) > 0.501:
                flags.append("occupancy_mismatch")
        if self.patients_present is not None and self.patients_waiting is not None:
            if self.patients_waiting > self.patients_present:
                flags.append("waiting_exceeds_present")
        return flags


class Hospital(BaseModel):
    id: str
    name: str = Field(min_length=1)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    emergency: Reading


class ProviderSource(BaseModel):
    licenseUrl: Literal["https://creativecommons.org/licenses/by/4.0/"]


class Attribution(BaseModel):
    url: Literal["https://patient.quebec"]


class Batch(BaseModel):
    schemaVersion: Literal["1.0"]
    msssUpdatedAt: AwareDatetime
    dataUpdatedAt: AwareDatetime
    stale: StrictBool
    count: Count
    hospitals: list[dict]
    source: ProviderSource
    attribution: Attribution


class InvalidBatch(ValueError):
    pass


def collection_scope(config: dict) -> dict:
    ids = config.get("site_ids")
    if (not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i.strip() for i in ids)
            or len(ids) != len(set(ids))):
        raise ValueError("permis_configures_invalides")
    for key in ("territory", "timezone"):
        if not isinstance(config.get(key), str) or not config[key].strip():
            raise ValueError("territoire_ou_fuseau_absent")
    return {"territory": config["territory"], "timezone": config["timezone"], "site_ids": ids.copy()}


def contract_hash(entry: dict) -> str:
    return digest(json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def parse_batch(body: bytes, site_ids: list[str], fetched_at: datetime):
    try:
        batch = Batch.model_validate_json(body)
        if batch.count != len(batch.hospitals):
            raise InvalidBatch("hospital_count")
        if max(batch.msssUpdatedAt, batch.dataUpdatedAt) > fetched_at:
            raise InvalidBatch("future_provider_time")
        sites = [Hospital.model_validate(h) for h in batch.hospitals if h.get("id") in site_ids]
        if sorted(h.id for h in sites) != sorted(site_ids) or not sites:
            raise InvalidBatch("missing_or_duplicate_site")
    except ValidationError as exc:
        issue = exc.errors(include_input=False)[0]
        raise InvalidBatch("schema:" + ".".join(map(str, issue["loc"]))) from exc
    stale = batch.stale or fetched_at - batch.msssUpdatedAt > timedelta(minutes=120)
    return batch, sites, stale


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def reading_hash(reading: Reading) -> str:
    return digest(json.dumps(reading.model_dump(), sort_keys=True, allow_nan=False).encode())


def archive_body(body: bytes, directory: Path):
    sha = digest(body)
    folder = directory / sha[:2]
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (sha + ".json.gz")
    if target.exists():
        try:
            restored = gzip.decompress(target.read_bytes())
        except (EOFError, gzip.BadGzipFile, zlib.error) as exc:
            raise OSError("archive_corrupt") from exc
        if digest(restored) != sha:
            raise OSError("archive_hash_mismatch")
    else:
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            name = tmp.name
        try:
            with open(name, "wb") as stream:
                stream.write(gzip.compress(body, mtime=0))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, target)
        finally:
            Path(name).unlink(missing_ok=True)
    return sha, target
