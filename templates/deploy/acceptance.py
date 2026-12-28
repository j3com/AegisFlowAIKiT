"""Link a real, operator-reviewed field record to the exact deployed artifact."""
import sys
sys.dont_write_bytecode = True
import argparse
from datetime import date
import re
from pathlib import Path
from kit_core import OUTPUT, child, main, moment, read_json, release_dir, require, save, sha, verify_release
from quality_gate import deployment_proof, promote


def contradictory(evidence):
    zero = r"(?:零|0+(?:\.0+)?(?!\d|\.\d))"
    # A trailing zero in a reference such as LAB-0 is not a count.
    count = rf"(?<![a-z0-9._/-]){zero}"
    passed = r"(?<![a-z0-9])pass(?:ed)?(?![a-z0-9])"
    pass_label = rf"{passed}(?:\s+rate)?"
    failed = r"(?<![a-z0-9])(?:fail(?:ed|ures?)?|errors?)(?![a-z0-9])"
    units = r"(?:(?:of\s+)?(?:tests?|(?:test\s+)?cases?)\s+)?"
    cn_units = r"(?:[次项个例]\s*)?(?:(?:测试(?:用例)?|用例)\s*)?"
    # Bind adjacent counts before stripping zero failures. Compare the zero in
    # "Passed 0 Failed 10" with the zero in "10 passed 0 failed".
    label = rf"(?:{pass_label}|{failed}|通过(?:次数|项数|数|率)?|失败(?:次数|数)?)"
    number = r"(?<![a-z0-9._/-])(?:零|[0-9]+(?:\.[0-9]+)?)(?!\d|\.\d)(?:\s*(?:/\s*\d+|[%％]))?"
    label_first = rf"({label})\s+({number})"
    count_first = rf"({number})\s*{units}{cn_units}(?:已)?({label})(?!\s*[:：=])"

    def bind_counts(match):
        if match[1]:
            first, value, second, other = match.groups()[:4]
        else:
            value, first, other, second = match.groups()[4:]
        return f"{first}={value} {second}={other}"

    separator = r"(?:\s+|\s*[,，;；]\s*|(?<=[过败])(?=[0-9零]))"
    evidence = re.sub(rf"{label_first}{separator}{label_first}|{count_first}{separator}{count_first}",
                      bind_counts, evidence, flags=re.I)
    # Explicit labels take precedence over adjacent counts, e.g. PASS=0 failures.
    if re.search(rf"(?:{pass_label}|通过(?:次数|项数|数|率)?)\s*(?:为|[:：=])\s*{zero}"
                 r"|(?:不|未能|没有|没能|未)\s*通过", evidence, re.I):
        return True
    # Treat "Failed 0" as a separate field so "1 failed 0 passed" stays contradictory.
    text = re.sub(rf"(?:失败|阻塞|错误)(?:次数|数)?\s*(?:为|[:：=])?\s*{zero}"
                  rf"|{failed}\s*[:：=]\s*{zero}"
                  rf"|(?:^|(?<=[,，;；。]))\s*failed\s+{zero}(?=\s*(?:[,，;；。.]|$))"
                  rf"|{count}\s*(?:次|项|个)\s*(?:失败|阻塞|错误)"
                  rf"|{count}(?:\s*[%％])?\s+{units}{failed}(?!\s*[:：=])"
                  r"|(?<=[a-z]-)error-\d+(?![a-z0-9])"
                  r"|(?:^|(?<=[\s，,。；;]))无阻塞项?(?=$|[\s，,。；;])", " ", evidence, flags=re.I)
    # Check unlabelled counts only after removing explicit zero failures.
    measure = rf"{count}(?:\s*(?:/\s*\d+|[%％]))?"
    return bool(re.search(rf"通过(?:次数|项数|数|率)?\s*{zero}"
                          rf"|{pass_label}\s+{zero}"
                          rf"|{measure}\s*{cn_units}(?:已)?通过"
                          rf"|{measure}\s*{units}{passed}"
                          rf"|{failed}|(?<![a-z0-9])(?:not[\s_-]*(?:pass(?:ed)?|ok|run|tested|executed|applicable)"
                          r"|blocked|skipped|pending|n/a)(?![a-z0-9])"
                          r"|错误|未(?:执行|运行|测试|实测|开展|进行|验证|验收|完成|登录)"
                          r"|失败|跳过|待(?:验证|执行|验收|测试)|阻塞|受阻|不适用", text, re.I))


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
            require(not contradictory(evidence), "通过结论与证据冲突 " + key)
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
    record = read_json(args.record, receipt=True)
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
