"""Link a real, operator-reviewed field record to the exact deployed artifact."""
import sys
sys.dont_write_bytecode = True
import argparse
from pathlib import Path
from kit_core import OUTPUT, child, main, moment, read_json, release_dir, require, save, sha, verify_release
from quality_gate import deployment_proof, promote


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
    require(record["accepted_by"].strip() and record["date"].strip(), "缺少验收人或日期")
    ids = {x.get("criterion") or x["requirement"] for x in gate["trace"]}
    require(set(record["results"]) == ids, "验收单与验收条件不一致，请逐个核对 criterion 或单项需求编号")
    require(all(x["status"] in ("PASS", "FAIL", "NOT_RUN") and x["evidence"].strip()
                for x in record["results"].values()), "每项需明确结论和证据")
    passed = all(x["status"] == "PASS" for x in record["results"].values())
    output = {"id": "ACCEPT-" + moment(), "status": "ACCEPTED" if passed else "INCOMPLETE",
              "release": "REL-" + data["version"], "product": data["product"], "commit": data["commit"],
              "trace": gate["trace"], "verification": gate["id"], "deployment": report["deployment_id"],
              "manifest_sha256": report["manifest_sha256"], "report_sha256": sha(args.report),
              "record_sha256": sha(args.record), "record": record}
    if not args.dry_run:
        save(child(OUTPUT, "acceptance/" + output["id"] + ".json"), output)
        require(passed, "验收仍有未通过项，已记录 " + output["id"])
    else:
        output["status"] = "PLAN"
    return output


if __name__ == "__main__":
    raise SystemExit(main(entry))
