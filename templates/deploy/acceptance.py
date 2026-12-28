"""Link a real, operator-reviewed field record to the exact deployed artifact."""
import sys
sys.dont_write_bytecode = True
import argparse
from datetime import date, datetime, timedelta
import hashlib
import json
import re
from pathlib import Path
from kit_core import (OUTPUT, checked_path, child, main, moment, read_json, release_dir, require,
                      save, sha, token, unique_fields, verify_release)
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


def receipt_snapshot(path):
    raw = checked_path(path).read_bytes()
    value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields)
    require(isinstance(value, dict), "回执必须是 JSON 对象")
    return value, hashlib.sha256(raw).hexdigest()


def site_day(instant, offset):
    # Python 3.14 normalizes 24:00 to the next day. Reject it before parsing.
    require(isinstance(instant, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z", instant),
        "核验时刻必须为 UTC YYYY-MM-DDTHH:MM:SSZ")
    require(isinstance(offset, str) and re.fullmatch(r"[+-][0-9]{2}:[0-5][0-9]", offset)
            and offset != "-00:00", "站点偏移无效")
    minutes = (int(offset[1:3]) * 60 + int(offset[4:])) * (-1 if offset[0] == "-" else 1)
    require(-720 <= minutes <= 840, "站点偏移超出范围")
    try:
        utc = datetime.fromisoformat(instant[:-1] + "+00:00")
        return (utc + timedelta(minutes=minutes)).date()
    except (ValueError, OverflowError) as error:
        raise ValueError("核验时刻或站点日期无效") from error


def verify_clock(path, expected, site, output):
    # The caller obtains both site and digest from an independent authorized channel.
    clock, digest = receipt_snapshot(path)
    require(digest == expected, "站点时间回执摘要不匹配")
    bindings = dict(deployment_id=output["deployment"], manifest_sha256=output["manifest_sha256"],
                    report_sha256=output["report_sha256"], record_sha256=output["record_sha256"])
    require(set(clock) == set(bindings) | {"purpose", "site", "source", "authorized_by",
                                          "verified_utc", "utc_offset"}
            and clock["purpose"] == "signoff-time-v1" and clock["site"] == token(site),
            "请核对站点时间回执格式、用途和站点")
    for field in ("authorized_by", "source", "deployment_id"):
        token(clock[field])
    require(all(clock[k] == value for k, value in bindings.items()), "站点时间回执与本次签收不匹配")
    day = site_day(clock["verified_utc"], clock["utc_offset"])
    require(date.fromisoformat(output["record"]["date"]) <= day, "签收日期晚于核验时的站点日期")
    return dict(site=site, site_date=day.isoformat(), verified_utc=clock["verified_utc"],
                utc_offset=clock["utc_offset"], sha256=digest)


def entry():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--require-site-clock", action="append", metavar="SITE",
                        help="按独立授权的站点时间回执核验签收日期")
    parser.add_argument("--site-clock", action="append", type=Path, metavar="FILE")
    parser.add_argument("--site-clock-sha256", action="append", metavar="SHA256")
    args = parser.parse_args()
    clock_args = (args.require_site_clock, args.site_clock, args.site_clock_sha256)
    strict = any(clock_args)
    if strict:
        require(all(items and len(items) == 1 for items in clock_args),
                "严格签收需各提供一次 --require-site-clock SITE、--site-clock 和 --site-clock-sha256")
    directory = release_dir(args.release)
    data = verify_release(directory)
    gate = promote(data, "production")
    if strict:
        try:
            from quality_gate import validate_deployment
        except ImportError as error:
            raise ValueError("请先核对配套部署脚本和 --registration --require-signoff") from error
        report, report_hash = receipt_snapshot(args.report)
        validate_deployment(directory, data, report)
        record, record_hash = receipt_snapshot(args.record)
    else:
        report = deployment_proof(directory, data, args.report)
        record = read_json(args.record, receipt=True)
        report_hash, record_hash = sha(args.report), sha(args.record)
    require(report["stage"] == "production", "客户验收需要生产部署或复检报告")
    require(record["deployment_id"] == report["deployment_id"] and
            record["manifest_sha256"] == report["manifest_sha256"], "验收单与实际部署不匹配")
    ids = {x.get("criterion") or x["requirement"] for x in gate["trace"]}
    passed = validate_results(record, ids)
    output = {"id": "ACCEPT-" + moment(), "status": "ACCEPTED" if passed else "INCOMPLETE",
              "release": "REL-" + data["version"], "product": data["product"], "commit": data["commit"],
              "trace": gate["trace"], "verification": gate["id"], "deployment": report["deployment_id"],
              "manifest_sha256": report["manifest_sha256"], "report_sha256": report_hash,
              "record_sha256": record_hash, "record": record}
    if strict:
        output["site_clock"] = verify_clock(args.site_clock[0], args.site_clock_sha256[0],
                                            args.require_site_clock[0], output)
    output["outstanding"] = sorted(key for key, row in record["results"].items() if row["status"] != "PASS")
    if not args.dry_run:
        save(child(OUTPUT, "acceptance/" + output["id"] + ".json"), output)
        require(passed, "验收仍有未通过项，已记录 " + output["id"])
    else:
        output["status"] = "PLAN"
    return output


if __name__ == "__main__":
    raise SystemExit(main(entry))
