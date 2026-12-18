"""Offline, synthetic return-visit benchmark. Run from a clean wheel environment."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing
import os
import platform
import sqlite3
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

START = datetime(2026, 1, 1, tzinfo=UTC)
CUTOFF = START + timedelta(days=2, hours=1)
SOURCES = 8
BYTES = 4096
CLAIMS = 256
VERSIONS = 4
QUERY = "What is the Oak parcel limit?"
TARGET = "c0000"


def peak_kib() -> int:
    if platform.system() == "Windows":
        import ctypes as ct

        class Counters(ct.Structure):
            _fields_ = [("cb", ct.c_ulong), ("faults", ct.c_ulong), ("sizes", ct.c_size_t * 8)]

        stats = Counters()
        stats.cb = ct.sizeof(stats)
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ct.c_void_p
        ok = ct.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo(
            ct.c_void_p(kernel.GetCurrentProcess()), ct.byref(stats), stats.cb
        )
        if not ok:
            raise ct.WinError(ct.get_last_error())
        return stats.sizes[0] // 1024

    import resource

    if platform.system() != "Linux":
        raise RuntimeError("RSS units verified only on Linux and Windows")
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def describe(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {f"p{p}": round(ordered[math.ceil(len(ordered) * p / 100) - 1], 4) for p in (50, 95, 99)}


def seed(root: Path, owners: int) -> None:
    from unittest.mock import patch

    from deepr.experts.beliefs import BeliefChange
    from deepr.experts.corpus_store import CorpusStore

    for idx in range(owners):
        directory = root / f"owner{idx}"
        corpus = CorpusStore(directory.name, storage_dir=directory / "corpus")
        for number in range(SOURCES):
            body = f"{directory.name} Oak parcel limit manual {number}. " + "A bounded observation. " * BYTES
            with patch("deepr.experts.corpus_store._utc_now_iso", return_value=START.isoformat()):
                corpus.add(body[:BYTES], origin_key=f"manual:{number}", fetched_at=START.isoformat())
        path = directory / "beliefs" / "events.jsonl"
        path.parent.mkdir(parents=True)
        with path.open("w", encoding="utf-8", newline="\n") as log:
            for version in range(VERSIONS):
                for number in range(CLAIMS):
                    event = BeliefChange(
                        belief_id=f"c{number:04}",
                        change_type="created" if version == 0 else "revised",
                        new_claim=f"{directory.name} limit {number} is {32 >> version} kg",
                        new_confidence=0.93,
                        timestamp=START + timedelta(days=version, seconds=number),
                        snapshot={"trust_class": "tertiary", "evidence_refs": [f"https://manual.example/v{version}"]},
                    )
                    log.write(json.dumps(event.to_dict(), sort_keys=True) + "\n")
        # A scratch index estimates point lookup cost only. It cannot represent
        # truncation, edge visibility or the consistency cost of keeping an index.
        with sqlite3.connect(directory / "probe.db") as db:
            db.execute("create table history (id text, event text)")
            rows = [(json.loads(line)["belief_id"], line) for line in path.read_text(encoding="utf-8").splitlines()]
            db.executemany("insert into history values (?,?)", rows)
            db.execute("create index claim_id on history(id)")
        db.close()


def visit(root: Path, owners: int) -> dict:
    from deepr.experts.beliefs import BeliefStore
    from deepr.experts.brief_contracts import ExpertBrief
    from deepr.experts.consult_context import gather_reference_passages
    from deepr.experts.corpus_store import CorpusStore
    from deepr.experts.historical_evidence import pack_historical_evidence
    from deepr.experts.knowledge_wiki import write_knowledge_view
    from deepr.experts.study_contracts import StudyResult

    marks: dict[str, float] = {}
    last = time.perf_counter_ns()

    def mark(stage: str) -> None:
        nonlocal last
        now = time.perf_counter_ns()
        marks[stage] = marks.get(stage, 0.0) + (now - last) / 1e6
        last = now

    digest = hashlib.sha256()
    for idx in range(owners):
        directory = root / f"owner{idx}"
        name = directory.name
        corpus = CorpusStore(name, storage_dir=directory / "corpus")
        store = BeliefStore(name, storage_dir=directory / "beliefs", read_only=True)
        entries = corpus.active_entries()
        mark("open")
        texts = [corpus.read_verified(e.sha256) for e in entries]
        if len(texts) != SOURCES or not all(texts):
            raise RuntimeError("Source verification failed")
        mark("verify")
        packet = pack_historical_evidence(store, observed_until=CUTOFF, belief_ref=TARGET)
        state = packet["matched_belief"]
        if (state["claim"], state["effective_confidence"]) != (f"{name} limit 0 is 8 kg", 0.60):
            raise RuntimeError("Historical answer changed")
        mark("history")
        passages = gather_reference_passages(QUERY, corpus)
        if len(passages) != 4 or any(name not in row[2] for row in passages):
            raise RuntimeError("Retrieval changed owner or count")
        mark("retrieve")
        wiki = write_knowledge_view(
            directory,
            study=StudyResult(expert_name=name, started_at=START.isoformat(), outcomes=[]),
            brief=ExpertBrief(expert_name=name, orientation=f"Limits for {name}"),
            entries=entries,
        )
        mark("wiki")
        digest.update(json.dumps([packet, passages, wiki.parent.name], sort_keys=True).encode())
        mark("serialize")
    return {"stages": marks, "digest": digest.hexdigest()}


def probes(root: Path) -> dict[str, float]:
    """Time overlapping component controls for one owner outside the visit."""
    from deepr.experts.beliefs import BeliefStore
    from deepr.experts.historical_evidence import diff_historical_evidence

    directory = root / "owner0"
    start = time.perf_counter_ns()
    data = (directory / "beliefs" / "events.jsonl").read_bytes()
    read = time.perf_counter_ns()
    hashes = hashlib.sha256(data).digest()
    hashed = time.perf_counter_ns()
    rows = [json.loads(line) for line in data.splitlines()]
    decoded = time.perf_counter_ns()
    with sqlite3.connect(directory / "probe.db") as db:
        matches = db.execute("select event from history where id=?", (TARGET,)).fetchall()
    db.close()
    indexed = time.perf_counter_ns()
    store = BeliefStore(directory.name, storage_dir=directory / "beliefs", read_only=True)
    diff = diff_historical_evidence(store, from_as_of=CUTOFF - timedelta(days=1), to_as_of=CUTOFF)
    compared = time.perf_counter_ns()
    if diff["summary"]["beliefs_revised"] != CLAIMS:
        raise RuntimeError("Diff did not find all revisions")
    if not hashes or len(matches) != VERSIONS or len(rows) != CLAIMS * VERSIONS:
        raise RuntimeError("Invalid control data")
    return {
        "history_diff": (compared - indexed) / 1e6,
        "log_read": (read - start) / 1e6,
        "log_sha256": (hashed - read) / 1e6,
        "json_decode": (decoded - hashed) / 1e6,
        "sqlite_open_lookup_close": (indexed - decoded) / 1e6,
    }


def trial(root: Path, owners: int) -> dict:
    result = {}
    for phase in ("cold", "warm"):
        started = time.perf_counter_ns()
        cpu = time.process_time_ns()
        record = visit(root, owners)
        if phase == "cold":
            result["first_done"] = time.perf_counter_ns() / 1e6
        result[phase] = {
            "total": (time.perf_counter_ns() - started) / 1e6,
            "cpu": (time.process_time_ns() - cpu) / 1e6,
            "peak_kib": peak_kib(),
            **record["stages"],
        }
        if result.setdefault("digest", record["digest"]) != record["digest"]:
            raise RuntimeError("Cold and warm outputs differ")
    result["controls"] = probes(root)
    return result


def run(root: Path, owners: int, runs: int) -> dict:
    seed(root, owners)
    expected = visit(root, owners)["digest"]
    rows = []
    for _ in range(runs):
        start = time.perf_counter_ns()
        with ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn")) as pool:
            sample = pool.submit(trial, root, owners).result(timeout=180)
        if sample.pop("digest") != expected:
            raise RuntimeError("Visit outputs differ")
        sample["cold"]["with_startup"] = sample.pop("first_done") - start / 1e6
        sample["cold"]["worker_startup"] = sample["cold"]["with_startup"] - sample["cold"]["total"]
        rows.append(sample)

    summary = {}
    for phase in ("cold", "warm", "controls"):
        summary[phase] = {key: describe([row[phase][key] for row in rows]) for key in rows[0][phase]}
        if phase != "controls":
            total = "with_startup" if phase == "cold" else "total"
            for name in ("history", "wiki"):
                remaining = [row[phase][total] - row[phase][name] for row in rows]
                summary[phase][f"p95_without_{name}"] = describe(remaining)["p95"]
    return {"owners": owners, "digest": expected, "summary": summary}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--owners", type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.runs <= 1000 or not 1 <= args.owners <= 16:
        parser.error("Use 1 to 1000 runs and 1 to 16 owners.")
    with tempfile.TemporaryDirectory(prefix="deepr-profile-") as scratch:
        root = Path(scratch)
        os.environ.update(
            PYTHON_DOTENV_DISABLED="1", DEEPR_DATA_DIR=str(root / "runtime"), DEEPR_EXPERTS_PATH=str(root / "experts")
        )
        import deepr

        print(
            json.dumps(
                {
                    "platform": platform.system(),
                    "kernel": platform.release(),
                    "python": platform.python_version(),
                    "version": deepr.__version__,
                    "cpu_count": os.cpu_count(),
                    "runs": args.runs,
                    "sources_per_owner": SOURCES,
                    "bytes_per_source": BYTES,
                    "events_per_owner": CLAIMS * VERSIONS,
                    **run(root, args.owners, args.runs),
                },
                indent=2,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
