"""Document catalog v1. Render an explicit audience projection without running project code."""
import hashlib
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
import unicodedata
from urllib.parse import quote, unquote

from kit_core import ROOT, OUTPUT, child, checked_path, files, require, sha, token
from verify_package import document_release

CATALOG = "docs/engineering/delivery-docs.json"
MAP = "docs/engineering/document-impact.json"
CHANGES = "docs/engineering/doc-changes.json"
CENTER = "06_使用说明书/交付中心"
ARCHIVE = "08_交付归档"
AUDIENCES = ("internal", "customer", "restricted")
LINK = re.compile(r"(!?)\[([^\]\n]*)\]\(([^()\n]+)\)")
HEADER = re.compile(r"^(#{1,6}) (.+)$")
ID = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,79}")
ASSETS = {".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}
MAX_SOURCE = 4 * 1024 * 1024


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


def stable(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def key(name):
    return unicodedata.normalize("NFC", name).casefold()


def source_bytes(path, limit=MAX_SOURCE):
    checked_path(path)
    require(path.is_file() and path.stat().st_nlink == 1 and path.stat().st_size <= limit,
            "DOC_PATH 文件缺失、共用原件或超出限制")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
        require(os.fstat(stream.fileno()).st_nlink == 1 and 0 < len(raw) <= limit,
                "DOC_PATH 文件为空或超出限制")
    return raw


def safe_name(name):
    require(isinstance(name, str) and name.startswith("deliverables/"), "DOC_ROOT 仅支持交付分册")
    child(ROOT, name)
    parts = name.split("/")[1:]
    require(len(parts) >= 2 and not key(parts[0]).startswith("08_") and
            all(not p.startswith(".") and p.isprintable() and not any(c in p for c in "%#[]()~") for p in parts),
            "DOC_ROOT 禁止归档、隐藏路径或保留字符")
    return "/".join(parts)


def texts(values, ids=False):
    return (isinstance(values, list) and all(isinstance(v, str) and v.strip()
            and v.isprintable() and (not ids or ID.fullmatch(v)) for v in values)
            and len(values) == len(set(values)))


def catalog(profile, product):
    path = child(ROOT, CATALOG)
    raw = source_bytes(path)
    from kit_core import unique_fields
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields)
    require(isinstance(data, dict) and set(data) == {"schemaVersion", "product", "docsProfile", "edition", "documents"}
            and type(data["schemaVersion"]) is int and data["schemaVersion"] == 1
            and data["product"] == product and data["docsProfile"] == profile,
            "DOC_SCHEMA 产品、规格或目录版本不匹配")
    token(data["edition"])
    books = data["documents"]
    require(isinstance(books, list) and 0 < len(books) <= 500, "DOC_COUNT 分册数量无效")
    names, ids, sections, parents = set(), set(), set(), set()
    for i, row in enumerate(books, 1):
        fields = {"id", "title", "ownerRole", "readers", "source", "assets", "classification",
                  "requirements", "tests", "applicability"}
        require(isinstance(row, dict) and fields <= set(row) <= fields | {"reason", "confirmedBy", "chapters"}
                and texts([row["id"]], True), f"DOC_FIELDS 第 {i} 项字段错误")
        ident = row["id"]
        require(key(ident) not in ids, f"DOC_DUP 重复 ID {ident}")
        ids.add(key(ident))
        require(all(texts([row[f]]) for f in ("title", "ownerRole")) and texts(row["readers"])
                and row["readers"] and texts(row["assets"]) and texts(row.get("chapters", []))
                and texts(row["requirements"], True)
                and texts(row["tests"], True) and row["classification"] in AUDIENCES
                and row["applicability"] in ("required", "optional", "na"), f"DOC_META {ident} 元数据无效")
        if row["applicability"] == "na":
            require(all(texts([row.get(k)]) for k in ("reason", "confirmedBy")), f"DOC_NA {ident} 缺确认依据")
        elif profile == "strict":
            require(row["requirements"] and row["tests"], f"DOC_TRACE {ident} 缺需求或测试编号")
        source = safe_name(row["source"])
        require(source.endswith(".md"), f"DOC_SOURCE {ident} 需要 Markdown")
        require(re.match(r"^0[1-7]_[^/]+/", source), "DOC_SECTION 需要分册目录")
        sections.add(source[:2])
        require(len(row["assets"]) <= 100 and len(names)+len(row["assets"])+2 <= 2500,
                "DOC_COUNT 资源过多")
        for name in [source, source[:-3]+".html", *(safe_name(v) for v in row["assets"])]:
            parts = key(name).split("/")
            ancestors = {"/".join(parts[:n]) for n in range(1, len(parts))}
            require(key(name) not in names and key(name) not in parents and not ancestors.intersection(names),
                    f"DOC_DUP {ident} 目标重名")
            parents.update(ancestors)
            names.add(key(name))
    if profile != "light":
        require({f"{i:02}" for i in range(1, 8)} <= sections, "DOC_SECTIONS 缺少分册声明")
    return data, sha_bytes(raw)


def slug(text):
    return re.sub(r"[^\w\u3400-\u9fff-]", "", re.sub(r"\s+", "-", text.lower().strip()))


def resolve_link(origin, target, pages, media, image):
    raw, _, fragment = target.partition("#")
    require(not re.search(r"%(?!20)", raw, re.I) and not raw.startswith("/") and
            not set(raw).intersection(":\\?") and target.strip() == target, "DOC_LINK 禁止外链或编码路径")
    parts = list(PurePosixPath(origin).parent.parts)
    if raw:
        for part in unquote(raw).split("/"):
            if part == "..":
                require(parts, "DOC_LINK 引用越界")
                parts.pop()
            elif part != ".":
                require(part, "DOC_LINK 空路径段")
                parts.append(part)
        name = "/".join(parts)
    else:
        name = origin
    if image:
        require(name in media and not fragment, "DOC_ASSET 未授权或缺失的图片")
    else:
        require(name in pages and (not fragment or unquote(fragment) in pages[name]),
                "DOC_LINK 引用或锚点不在当前受众范围")
    path = unquote(raw)
    if not image and path:
        path = path[:-3] + ".html"
    return quote(path, safe="/-._") + ("#" + quote(unquote(fragment)) if fragment else "")


def render(name, body, headings, media, references=None):
    def inline(line):
        result = []
        pos = 0
        for match in LINK.finditer(line):
            image, label, url = match.groups()
            part = line[pos:match.start()]
            require("](" not in part, "DOC_MARKUP 不支持的链接写法")
            result.append(html.escape(part))
            href = resolve_link(name, url, headings, media, image)
            if references is not None:
                references.append(url)
            label = html.escape(label)
            result.append(f'<img src="{href}" alt="{label}">' if image else f'<a href="{href}">{label}</a>')
            pos = match.end()
        require("](" not in line[pos:] and not re.search(r"\]\s*\[|^\s*\[[^\]]+\]:", line),
                "DOC_MARKUP 不支持的引用式链接")
        return "".join(result) + html.escape(line[pos:])

    rows, code = [], False
    for line in body.splitlines():
        if line.startswith("~~~") or line.startswith(chr(96)*3):
            rows.append("</code></pre>" if code else "<pre><code>")
            code = not code
        elif code:
            rows.append(html.escape(line))
        elif match := HEADER.fullmatch(line):
            level, label = len(match[1]), match[2]
            rows.append(f'<h{level} id="{slug(label)}">{inline(label)}</h{level}>')
        elif line.strip():
            require(not line.strip().startswith("|"), "DOC_MARKUP 当前版本不支持表格，请拆为段落")
            rows.append("<p>"+inline(line)+"</p>")
    require(not code, "DOC_MARKUP 代码块未关闭")
    return "\n".join(rows)


def anchors(body):
    ids = set()
    code = False
    for line in body.splitlines():
        if line.startswith("~~~") or line.startswith(chr(96)*3):
            code = not code
        elif not code and (match := HEADER.fullmatch(line)):
            anchor = slug(match[2])
            require(anchor and anchor not in ids, "DOC_ANCHOR 空锚点或标题重复")
            ids.add(anchor)
    return ids


CSS = """
:root{color-scheme:light dark;--bg:#f0f5f5;--paper:#fff;--ink:#16333a;--accent:#00665e;--line:#cddbdc}
@media(prefers-color-scheme:dark){:root{--bg:#111e24;--paper:#192c34;--ink:#e4f2f1;--accent:#7de2d0;--line:#37515b}}
*{box-sizing:border-box}body{background:var(--bg);color:var(--ink);font:16px/1.75 system-ui,sans-serif;
margin:0;overflow-wrap:anywhere}main{width:min(100% - 32px,960px);margin:32px auto}
a{color:var(--accent);text-underline-offset:4px}header{border-bottom:1px solid var(--line);padding:16px 0}
small{font-size:14px}h1{font-size:clamp(26px,4vw,40px);line-height:1.35;margin:24px 0}
input,article,section{background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:20px}
input{font:inherit;width:100%;padding:12px 16px;color:inherit;margin:8px 0}
nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,272px),1fr));gap:16px;margin:16px 0}
section a{display:block;font-size:20px;font-weight:650;margin:8px 0}
section:hover{border-color:var(--accent)}article{margin:16px 0}img{max-width:100%;height:auto}
pre{overflow:auto;background:var(--bg);padding:16px}footer{border-top:1px solid var(--line);padding:16px 0}
"""
SEARCH = """<script>
const input=document.querySelector('input'), items=[...document.querySelectorAll('section')];
input.addEventListener('input',()=>{
 const term=input.value.trim().toLowerCase();
 for(const item of items) item.hidden=!item.textContent.toLowerCase().includes(term);
 document.querySelector('output').textContent='匹配 '+items.filter(item=>!item.hidden).length+' 册';
});
</script>"""


def page(title, identity, content, home=None):
    brand = f'<a href="{home}">← 交付中心</a> · ' if home else ""
    return (f'<!doctype html><html lang="zh-CN" data-aegis-docs="1"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'img-src \'self\' file:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; base-uri \'none\'">'
            f'<title>{html.escape(title)}</title><style>{CSS}</style><main>'
            f'<header>{brand}{html.escape(identity)}</header>{content}'
            '<footer>离线资料 · 交付与现场验收以独立核验记录为准</footer></main>'
            + ("" if home else SEARCH) + '</html>\n').encode()


def visible(row, audience):
    return row["applicability"] != "na" and (
        audience == "restricted" or row["classification"] in ("customer", audience))


def excluded_hashes(projection, product):
    # Only the packaging authority computes fingerprints of excluded local sources.
    # Neither the fingerprints nor the source names go in the public projection.
    cat, digest = catalog(projection["profile"], product)
    require(digest == projection["catalog_sha256"], "DOC_DRIFT 目录已变化")
    blocked = {digest}
    for name in (MAP, CHANGES):
        private = child(ROOT, name)
        if private.exists():
            blocked.add(sha_bytes(source_bytes(private)))
    for row in cat["documents"]:
        if visible(row, projection["audience"]):
            continue
        for rel in [row["source"], *row["assets"]]:
            path = child(ROOT, rel)
            if row["applicability"] == "na" and not path.exists():
                continue
            require(path.is_file() and path.stat().st_nlink == 1 and path.stat().st_size <= MAX_SOURCE,
                    "DOC_SCOPE 无法核验未选资料指纹")
            blocked.add(sha(path))
    return blocked


MIGRATION_PREFIX = b'{"aegisMigrationV1":'


def check_import(path, digest, blocked):
    require(digest not in blocked, "DOC_SCOPE 附件或制品含非授权资料副本")
    with path.open("rb") as stream:
        prefix = stream.read(4096)
    require(not (prefix.startswith(MIGRATION_PREFIX) or prefix.startswith("# 交付中心".encode()) or b'data-aegis-docs="1"' in prefix or
                 (b'<html lang="zh-CN">' in prefix and CSS.encode() in prefix)),
            "DOC_SCOPE 禁止收录迁移备份或已编制交付中心")


def sources(rows):
    from delivery import CONTENT
    outputs, headings, bodies, by_id = {}, {}, {}, {}
    size = 0
    for row in rows:
        require(not CONTENT.search(stable(row)), "DOC_SECRET 请先脱敏元数据")
        for rel in [row["source"], *row["assets"]]:
            name = safe_name(rel)
            require(name.split("/")[0] == safe_name(row["source"]).split("/")[0],
                    "DOC_ASSET 图片必须位于本册授权分区")
            raw = source_bytes(child(ROOT, rel))
            require(not raw.startswith(MIGRATION_PREFIX), "DOC_SCOPE 禁止把迁移备份编入分册")
            size += len(raw)
            require(size <= 64*1024*1024 and not CONTENT.search(raw), "DOC_INPUT 资料超限或需要脱敏")
            if rel == row["source"]:
                text = raw.decode("utf-8-sig")
                require(text.strip() and "[待编写]" not in text, "DOC_DRAFT 初稿未完成")
                require(not re.search(
                    r"[\x00-\x08\x0b\x0c\x0e-\x1f]|<[/!a-zA-Z]|(?:https?|file|javascript|data):", text, re.I),
                    "DOC_CONTENT 正文为空、草稿或含不支持的活动内容")
                bodies[name] = text
                headings[name] = anchors(text)
                require(set(row.get("chapters", [])) <= headings[name], "DOC_CHAPTER 缺少登记章节")
            else:
                magic = ASSETS.get(Path(rel).suffix.lower())
                require(magic and raw.startswith(magic), "DOC_IMAGE 仅支持声明的 PNG 或 JPEG")
            outputs[name] = raw
            by_id[name] = row["id"]
    return outputs, headings, bodies, by_id


def compile_set(profile, release, audience, kind):
    require(audience in AUDIENCES and (kind == "internal" or audience == "customer"),
            "DOC_AUDIENCE 外部交付仅允许客户资料")
    release_hash = sha(child(release, "manifest.json"))
    data = document_release(release)
    cat, digest = catalog(profile, data["product"])
    reader = {"internal": "内部", "restricted": "受限", "customer": "客户"}[audience]
    usage = {"internal": "内部核对", "demo": "演示", "customer": "客户交付", "offline": "离线交付", "upgrade": "升级"}[kind]
    identity = f'{data["product"]} · v{data["version"]} · 文档 {cat["edition"]} · {reader}读者 · {usage}'
    rows = [r for r in cat["documents"] if visible(r, audience)]
    require(rows, "DOC_EMPTY 没有适用的授权分册")
    outputs, headings, bodies, by_id = sources(rows)
    cards, index = [], ["# 交付中心", "", identity, ""]
    for row in rows:
        name = safe_name(row["source"])
        target = name[:-3] + ".html"
        media = {safe_name(v) for v in row["assets"]}
        body = render(name, bodies[name], headings, media)
        label = html.escape(row["title"])
        role = html.escape("、".join(row["readers"]))
        trace = " · ".join(row["requirements"]+row["tests"])
        meta = f'<small>{row["id"]} · {role}</small>'
        home = "../" * name.count("/") + "README.html"
        outputs[target] = page(row["title"], identity, f'<article>{meta}{body}<p>{trace}</p></article>', home)
        by_id[target] = row["id"]
        cards.append(f'<section>{meta}<a href="{quote(target)}">{label}</a><small>{trace}</small>'
                     f'<span hidden>{html.escape(bodies[name])}</span></section>')
        index.append(f'- [{row["id"]}]({quote(name)}) · {re.sub(r"[^一-鿿A-Za-z0-9 。_-]", " ", row["title"])}')
    content = ('<h1>交付中心</h1><label>搜索分册、岗位、编号或正文'
               '<input type="search" placeholder="输入关键词筛选" autocomplete="off"></label>'
               f'<output aria-live="polite">共 {len(rows)} 册</output><nav>{"".join(cards)}</nav>')
    outputs["README.html"] = page("交付中心", identity, content)
    outputs["README.md"] = ("\n".join(index)+"\n").encode()
    tools = ["deploy/"+f for f in ("delivery.py", "document_set.py", "verify_package.py",
                                   "kit_core.py", "quality_gate.py")] + ["scripts/documents/main.py"]
    require(release_hash == sha(child(release, "manifest.json")), "DOC_DRIFT 构建清单变化")
    projection = dict(schemaVersion=1, edition=cat["edition"], profile=profile, audience=audience,
                      type=kind, release_sha256=release_hash, catalog_sha256=digest,
                      generator_sha256=sha_bytes(stable([sha(child(ROOT, p)) for p in tools])),
                      files={name: dict(id=by_id.get(name, "INDEX"), size=len(value), sha256=sha_bytes(value))
                             for name, value in outputs.items()})
    return projection, outputs


def verify_outputs(directory, expected):
    require({p.relative_to(directory).as_posix() for p in files(directory)} == expected.keys(),
            "DOC_STALE 输出文件集合变化")
    for name, value in expected.items():
        path = child(directory, name)
        require(path.stat().st_nlink == 1 and sha(path) == sha_bytes(value), "DOC_STALE 派生资料损坏")


def publish(stage, dest):
    # A lock serializes cooperating writers. A stale lock requires manual inspection.
    lock = checked_path(dest.with_name(dest.name+".lock"))
    lock.mkdir()
    try:
        require(not checked_path(dest).exists(), "DOC_EXISTS 已有同名目录")
        stage.rename(dest)
    finally:
        lock.rmdir()


def prepare(profile, release, audience, kind, *, build=False, dry=False):
    projection, outputs = compile_set(profile, release, audience, kind)
    stamp = sha_bytes(stable(projection))
    dest = child(OUTPUT, "documents/"+stamp)
    if dest.exists() or not build:
        verify_outputs(dest, outputs)
    elif not dry:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp)/"docs"
            for name, raw in outputs.items():
                target = child(stage, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            verify_outputs(stage, outputs)
            require(compile_set(profile, release, audience, kind)[0] == projection, "DOC_DRIFT 来源变化")
            publish(stage, dest)
    return projection, dest


def approve(args, pin, profile):
    from datetime import date, datetime, timezone
    from kit_core import unique_fields
    require(args.review and args.review_sha256, "DOC_REVIEW 需独立复核原件及外部摘要")
    require("~" not in args.review and args.review.startswith("docs/") and args.review != CATALOG, "DOC_REVIEW 需要独立记录")
    raw = source_bytes(child(ROOT, args.review))
    require(sha_bytes(raw) == args.review_sha256, "DOC_REVIEW 复核原件变化")
    record = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields)
    fields = {"documents_sha256", "decision", "reviewer", "date"}
    require(isinstance(record, dict), "DOC_REVIEW 需要审阅对象")
    if profile == "strict":
        fields.update({"impact", "recovery"})
        require(all(texts([record[k]]) for k in ("impact", "recovery")), "DOC_REVIEW 缺影响或恢复依据")
    require(isinstance(record, dict) and set(record) == fields and record["decision"] == "APPROVED"
            and record["documents_sha256"] == pin and texts([record["reviewer"]])
            and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", record["date"])
            and date.fromisoformat(record["date"]) <= datetime.now(timezone.utc).date(),
            "DOC_REVIEW 复核未通过、日期无效或资料已变化")
    return args.review_sha256
