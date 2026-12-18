"""Link a real, operator-reviewed field record to the exact deployed artifact."""
import sys
sys.dont_write_bytecode = True
import argparse
from datetime import date
import re
from pathlib import Path
from kit_core import OUTPUT, child, main, moment, read_json, release_dir, require, save, sha, verify_release
from quality_gate import deployment_proof, promote


def validate_results(record, ids):
    try:
        valid_date = date.fromisoformat(record["date"]).isoformat() == record["date"]
    except (ValueError, TypeError):
        valid_date = False
    require(valid_date and record["accepted_by"].strip(), "请填写验收人和有效日期 YYYY-MM-DD")
    results = record["results"]
    require(isinstance(results, dict) and results and set(results) == ids,
            "验收单与验收条件不一致，请逐个核对 criterion 或单项需求编号")
    for key, row in results.items():
        evidence = row["evidence"].strip()
        require(row["status"] in ("PASS", "FAIL", "NOT_RUN", "BLOCKED", "SKIPPED", "NOT_APPLICABLE") and evidence, "每项需明确结论和证据")
        if row["status"] == "PASS":
            # Only remove explicit zero counts or a standalone no-blocker phrase.
            text = re.sub(r"(?:失败|阻塞)(?:次数|数)?\s*(?:为|[:：=])?\s*(?:零|0(?![\d.]))"
                          r"|(?<![\d.])(?:零|0)\s*次(?:失败|阻塞)"
                          r"|(?:^|(?<=[\s，,。；;]))无阻塞项?(?=$|[\s，,。；;])", "", evidence)
            conflict = re.search(r"(?<![a-z0-9])(?:not[ _-]?(?:run|tested|executed)|fail(?:ed)?|blocked|skipped|pending|not[ _-]?applicable|n/a)"
                                 r"(?![a-z0-9])|未(?:执行|运行|测试|实测|通过|开展|进行|验证|验收|完成|登录)|失败|跳过|待(?:验证|执行|验收|测试)|阻塞|受阻|不适用",
                                 text, re.I)
            require(not conflict, "通过结论与证据冲突 " + key)
    return all(row["status"] == "PASS" for row in results.values())


def entry():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    directory = release_dir(args.release)
    data = verify_release(directory)
    gate = promote(data, "production")
    report = deployment_proof(directory, data, args.report)
    require(report["stage"] == "production", "客户验收需要生产部署或复检报告")
    record = read_json(args.record)
    require(record["deployment_id"] == report["deployment_id"] and
            record["manifest_sha256"] == report["manifest_sha256"], "验收单与实际部署不匹配")
    ids = {x.get("criterion") or x["requirement"] for x in gate["trace"]}
    passed = validate_results(record, ids)
    output = {"id": "ACCEPT-" + moment(), "status": "ACCEPTED" if passed else "INCOMPLETE",
              "release": "REL-" + data["version"], "product": data["product"], "commit": data["commit"],
              "trace": gate["trace"], "verification": gate["id"], "deployment": report["deployment_id"],
              "manifest_sha256": report["manifest_sha256"], "report_sha256": sha(args.report),
              "record_sha256": sha(args.record), "record": record}
    output["outstanding"] = sorted(key for key, row in record["results"].items() if row["status"] != "PASS")
    if not args.dry_run:
        save(child(OUTPUT, "acceptance/" + output["id"] + ".json"), output)
        require(passed, "验收仍有未通过项，已记录 " + output["id"])
    else:
        output["status"] = "PLAN"
    return output


if __name__ == "__main__":
    raise SystemExit(main(entry))
