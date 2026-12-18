"""Cross-check a private retention index offline. No external records are opened."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re

from kit_core import checked_path, main, read_json
from quality_gate import promote
from risk import digest


class ReviewError(ValueError):
    """Only these fixed messages may be shared."""


def require(condition, reason):
    if not condition:
        raise ReviewError(reason)


def read_evidence(path):
    raw = checked_path(path).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def check_index(index, manifest, staging):
    data, checksum = read_evidence(manifest)
    report, report_hash = read_evidence(staging)
    gate = promote(data, "production")
    require(data["status"] == "PASS" and index["manifest_sha256"] == checksum
            and data["verification"] == gate["id"], "清单或构建记录不符")
    require(report["stage"] == "staging" and report["status"] == "PASS"
            and report["id"] == gate["staging"]["id"] and report_hash == gate["staging"]["sha256"]
            and all(report[key] == data[key] for key in ("commit", "product", "version"))
            and index["commit"] == data["commit"], "集成记录或提交不符")
    require(index["owner"].strip() and re.fullmatch(r"TASK-[A-Za-z0-9._-]+", index["task"]),
            "缺少负责人或任务编号")
    for key in ("evidence_ref", "recovery_ref"):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{1,199}", index[key]),
                "缺少受控引用或引用格式错误")
    until = date.fromisoformat(index["retain_until"])
    recovery = date.fromisoformat(index["recovery_date"])
    require(index["retain_until"] == until.isoformat() and index["recovery_date"] == recovery.isoformat()
            and recovery <= date.today() <= until and index["recovery_result"] == "PASS",
            "留存已过期或恢复演练待确认")
    ids = index["regression_ids"]
    require(isinstance(ids, list) and ids and all(isinstance(s, str) and s.strip() for s in ids)
            and len(ids) == len(set(ids)), "缺少回归编号或编号重复")
    mapping = gate["checks"]["test"]["mapping"]
    require(report["checks"]["test"]["mapping"] == mapping
            and {digest(case) for case in ids} <= set(mapping["case_hashes"]),
            "回归编号缺少同版本集成和生产实测证明")
    return {"status": "INDEX_MATCH", "manifest_sha256": checksum, "staging_sha256": report_hash,
            "regression_count": len(ids), "external_records_checked": False}


def entry():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "staging", "record"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        return check_index(read_json(args.record), args.manifest, args.staging)
    except ReviewError as error:
        raise ValueError("待复核，" + str(error)) from error
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as error:
        raise ValueError("待复核，输入缺失或格式不符") from error


if __name__ == "__main__":
    raise SystemExit(main(entry))
