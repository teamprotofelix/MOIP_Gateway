"""Read-only audit of a built Gateway; reports evidence, never publishes data."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, unquote

from jsonschema import Draft202012Validator, FormatChecker

from tools.build import check, PRODUCTION, PREVIEW
from tools.open_gateway import contracts, encoded

BASELINE = "0.9.0"
MANIFESTS = {"/api/v1/manifest.json": "static", "/api/v1/observatory/manifest.json": "observatory"}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(root, path):
    def pairs(items):
        result = dict(items)
        need(len(result) == len(items), "duplicate JSON key")
        return result
    def bad_constant(_):
        raise ValueError("non-finite JSON number")
    return json.loads((root / path.lstrip("/")).read_text(encoding="utf-8"),
                      object_pairs_hook=pairs, parse_constant=bad_constant)

def expected_schema(path, schemas):
    prefix = "/api/v1/"
    need(re.fullmatch(r"/api/v1/(?:[a-z0-9-]+/)*[a-z0-9-]+\.json", path) is not None, "invalid API resource path")
    if path in schemas:
        return None
    name = path[len(prefix):-5]
    kind = {"index": "discovery", "observatory/latest": "observatory", "observatory/manifest": "manifest"}.get(name)
    if kind is None and re.fullmatch(r"services/[a-z0-9-]+", name):
        kind = "service"
    if kind is None and re.fullmatch(r"knowledge/[a-z0-9-]+", name):
        kind = "knowledge-document"
    if kind is None and name in {"gateway", "services", "capabilities", "intents", "domains", "ecosystem", "relationships", "knowledge", "manifest", "agent-guide"}:
        kind = name
    spec = prefix + "schemas/" + str(kind) + ".json"
    need(spec in schemas, "unknown API resource")
    return spec

def files(root):
    return {p.relative_to(root).as_posix(): sha(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file()}

def unique(rows, key="id"):
    result = {r[key]: r for r in rows}
    need(len(result) == len(rows), "duplicate public identity")
    return result

def api(root):
    version = read(root, "version.json")
    need(version["environment"] in ("preview", "production"), "invalid environment")
    index = read(root, "api/v1/index.json")
    resources = unique(index["data"]["resources"], "path")
    actual = {"/" + p.relative_to(root).as_posix() for p in (root / "api/v1").rglob("*.json")}
    need(set(resources) == actual, "discovery completeness")
    schemas = {"/api/v1/schemas/" + name + ".json": spec for name, spec in contracts().items()}
    need({p for p in resources if p.startswith("/api/v1/schemas/")} == set(schemas), "schema completeness")
    for path, spec in schemas.items():
        Draft202012Validator.check_schema(spec)
        need(read(root, path) == spec, "schema differs from generator contract")
    for path, resource in resources.items():
        need(resource["method"] == "GET", "unexpected method")
        need(resource["schema"] == expected_schema(path, schemas), "unexpected resource/schema mapping")
        need(resource["dynamic"] == path.startswith("/api/v1/observatory/"), "dynamic scope mismatch")
        if path in schemas:
            need(resource["schema"] is None, "schema has unexpected pointer")
            continue
        need(resource["schema"] in schemas, "missing schema")
        data = read(root, path)
        Draft202012Validator(schemas[resource["schema"]], format_checker=FormatChecker()).validate(data)
        need(data["gatewayVersion"] == version["version"] and data["environment"] == version["environment"], "mixed publication")
    for path, scope in MANIFESTS.items():
        m = read(root, path)["data"]
        entries = unique(m["entries"], "path")
        expected = {p for p, r in resources.items() if r["dynamic"] == (scope == "observatory")} - {path}
        need(m["scope"] == scope and set(entries) == expected, "manifest scope or completeness")
        need(m["publicationId"] == sha(encoded(m["entries"])), "manifest publication identifier")
        for p, e in entries.items():
            raw = (root / p.lstrip("/")).read_bytes()
            need(e["sha256"] == sha(raw) and e["bytes"] == len(raw) and e["schema"] == resources[p]["schema"], "manifest byte or schema mismatch")
    return resources

def cross_references(root):
    def data(name):
        return read(root, "api/v1/" + name + ".json")["data"]
    services = unique(data("services"))
    legacy = unique(read(root, "api/services.json")["services"])
    intents, caps, docs = (unique(data(k)) for k in ("intents", "capabilities", "knowledge"))
    eco = data("ecosystem")
    es, domains = unique(eco["services"]), unique(data("domains"))
    targets = unique(data("observatory/latest")["targets"])
    need(set(services) == set(legacy), "legacy catalog mismatch")
    for sid, service in services.items():
        need(service == data("services/" + sid), "service detail mismatch")
        need(service["name"] == legacy[sid]["title"] and service["description"] == legacy[sid]["description"], "service display mismatch")
        for key, allowed in (("intentIds", intents), ("capabilityIds", caps), ("knowledgeIds", docs), ("domains", domains), ("monitorIds", targets)):
            need(set(service[key]) <= set(allowed), "unknown service reference")
    for intent in intents.values():
        for key in ("primaryServices", "relatedServices", "workflow"):
            need(set(intent[key]) <= set(services), "unknown intent service")
        need(set(intent["knowledgeIds"]) <= set(docs), "unknown intent document")
    for cid, cap in caps.items():
        need(set(cap["serviceIds"]) <= set(services) and set(cap["intentIds"]) <= set(intents) and set(cap["knowledgeIds"]) <= set(docs), "unknown capability reference")
        need(cid in intents and cap["serviceIds"] == intents[cid]["primaryServices"], "capability intent mismatch")
    for row in eco["mappings"]:
        need(row["gatewayServiceId"] in services and row["ecosystemServiceId"] in es, "unknown mapping")
    for row in es.values():
        need(set(row["domains"]) <= set(domains), "unknown ecosystem domain")
    nodes = {"ecosystem:" + i for i in es} | {"domain:" + i for i in domains}
    for row in data("relationships"):
        need(row["source"] in nodes and row["target"] in nodes, "unknown relation endpoint")
    for target in targets.values():
        for key, allowed in (("gatewayServiceId", services), ("ecosystemServiceId", es)):
            need(target[key] is None or target[key] in allowed, "unknown monitor target")
        if not target["enabled"]:
            need(target["measurement"] == "excluded" and target["latest"] is None and target["latestIncident"] is None, "excluded observation evidence")
    catalog = read(root, "data/knowledge/catalog.json")
    search = read(root, "data/knowledge/search-index.json")
    publication = read(root, "data/knowledge/publication.json")
    c, s = unique(catalog["documents"]), unique(search["documents"])
    need(set(docs) == set(c) == set(s), "knowledge publication membership")
    need(catalog["publication"] == search["publication"] == publication["publication"], "knowledge publication identifier")
    need(sha((root / "data/knowledge/search-index.json").read_bytes()) == publication["searchIndexSha256"], "knowledge index digest")
    for route, digest in publication["htmlSha256"].items():
        need(sha((root / route.lstrip("/") / "index.html").read_bytes()) == digest, "knowledge HTML digest")
    for did, doc in docs.items():
        need(c[did]["public"] and c[did]["status"] != "draft", "nonpublic document")
        detail = data("knowledge/" + did)
        need(detail["metadata"] == doc, "document metadata mismatch")
        need(detail["sections"] == s[did]["sections"] if doc["bodyAvailable"] else detail["sections"] == [], "document body mismatch")
        need(set(doc["services"]) <= set(services) and set(doc["domains"]) <= set(domains) and set(doc["related"]) <= set(docs), "unknown document reference")

class Html(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])

def internal_links(root):
    check(root)
    parsed = {}
    for page in root.rglob("*.html"):
        parser = Html()
        parser.feed(page.read_text(encoding="utf-8"))
        parsed[page] = parser
    for page, parser in parsed.items():
        for href in parser.links:
            url = urlsplit(urljoin(PRODUCTION + "/" + page.relative_to(root).as_posix(), href))
            if url.scheme not in ("http", "https") or url.netloc not in (urlsplit(PRODUCTION).netloc, urlsplit(PREVIEW).netloc, "www.moip.ai.kr"):
                continue
            if not url.fragment or url.fragment.startswith(":~:text="):
                continue
            target = root / unquote(url.path).lstrip("/")
            if target.is_dir():
                target /= "index.html"
            if target in parsed:
                need(unquote(url.fragment) in parsed[target].ids, "missing HTML anchor")

# Limited checks of built public HTML and common credential formats.
# Not a replacement for a vulnerability scan, DLP or independent security review.
CREDENTIALS = (
    re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,255}|github_pat_[A-Za-z0-9_]{30,255})\b"),
    re.compile(r"\bAKIA[A-Z0-9]{16}\b"),
)
TEXT_SUFFIXES = {".html", ".js", ".json", ".css", ".txt", ".md", ".svg"}

class SafetyHtml(HTMLParser):
    def __init__(self):
        super().__init__()
        self.main = False
        self.skip = False
        self.heading = False
        self.lang = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        need(not any(k.startswith("on") or k == "srcdoc" for k in a), "inline event or srcdoc")
        need(tag not in {"iframe", "object", "embed", "base"}, "unexpected active embed")
        for key in ("href", "src", "xlink:href", "action", "formaction"):
            value = re.sub(r"[\x00-\x20\x7f]", "", a.get(key) or "")
            need(not re.match(r"(?i)^(?:javascript|vbscript|data):", value), "dangerous URL scheme")
        if tag == "script":
            src = a.get("src") or ""
            need(src.startswith("/") and not src.startswith("//") and not urlsplit(src).netloc and not "\\" in src, "nonlocal or inline script")
        if tag == "meta" and (a.get("http-equiv") or "").lower() == "refresh":
            raise ValueError("unexpected meta refresh")
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "main" and a.get("id") == "main":
            self.main = True
        if tag == "a" and a.get("href") == "#main":
            self.skip = True
        if tag == "h1":
            self.heading = True
        if tag == "img":
            need("alt" in a, "missing image alt attribute")

def static_safety(root):
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        content = path.read_text(encoding="utf-8")
        need(not any(pattern.search(content) for pattern in CREDENTIALS), "possible credential pattern")
        if path.suffix.lower() == ".html":
            parser = SafetyHtml()
            parser.feed(content)
            need(parser.lang in {"ko", "en", "ja"}, "invalid document language")
            need(parser.main and parser.skip and parser.heading, "missing main, skip target or top heading")

def precache(root):
    text = (root / "sw.js").read_text(encoding="utf-8")
    match = re.search(r"const PRECACHE_FILES = (\[.*?\]);", text)
    need(match is not None, "missing precache contract")
    cache = json.loads(match[1])
    need(len(cache) == len(set(cache)), "duplicate precache")
    need({"index.html", "version.json", "api/v1/index.json", "api/v1/services.json"} <= set(cache), "missing core precache")
    for path in cache:
        target = root / path
        need(target.resolve().is_relative_to(root.resolve()) and target.is_file(), "invalid precache path")
        need(not path.startswith(("monitoring/", "api/v1/observatory/")), "dynamic observation precached")

def compatible(root, baseline, mode="contract"):
    need(mode in ("release", "contract"), "invalid baseline mode")
    if mode == "release":
        need(read(baseline, "version.json")["version"] == BASELINE, "wrong release baseline")
        need(read(root, "version.json")["version"] == "1.0.0", "wrong release candidate")
    old = read(baseline, "api/v1/index.json")["data"]["resources"]
    new = read(root, "api/v1/index.json")["data"]["resources"]
    old_routes, new_routes = unique(old, "path"), unique(new, "path")
    need(all(new_routes.get(path) == row for path, row in old_routes.items()), "existing API route or discovery contract changed")
    if mode == "release":
        need(old_routes == new_routes, "release API route set changed")
    for row in old:
        p = row["path"]
        a, b = read(baseline, p), read(root, p)
        if p.startswith("/api/v1/schemas/"):
            need(a == b, "strict API schema changed")
            continue
        # Later releases may update approved records and add routes, but the
        # candidate must still satisfy all existing schemas and retain routes.
        if mode == "contract":
            Draft202012Validator(read(baseline, row["schema"]), format_checker=FormatChecker()).validate(b)
            continue
        a.pop("gatewayVersion")
        b.pop("gatewayVersion")
        if p in MANIFESTS:
            # Hashes and publication IDs change with release envelopes; independently
            # audit current bytes instead of requiring the prior byte digest.
            for value in (a, b):
                value["data"].pop("publicationId")
                for e in value["data"]["entries"]:
                    e.pop("sha256")
                    e.pop("bytes")
        need(a == b, "API data or semantics changed")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--baseline-mode", choices=("release", "contract"), default="contract")
    parser.add_argument("--repeat", type=Path)
    parser.add_argument("--report", type=Path, default=Path("release-audit.json"))
    args = parser.parse_args()
    root = args.dist.resolve()
    results = []
    def run(name, action):
        if action is None:
            results.append({"check": name, "status": "NOT_TESTED"})
            return
        try:
            action()
            results.append({"check": name, "status": "PASS"})
        except Exception as exc:
            # Do not put raw rejected content or validation payloads in public logs.
            results.append({"check": name, "status": "FAIL", "errorType": type(exc).__name__})
    run("api schemas, manifests and environment", lambda: api(root))
    run("cross-system public references and knowledge publication", lambda: cross_references(root))
    run("internal links and static HTML anchors", lambda: internal_links(root))
    run("PWA precache boundaries", lambda: precache(root))
    run("static HTML safety, common credential patterns and basic accessibility", lambda: static_safety(root))
    label = "pinned 0.9.0 release API identity" if args.baseline_mode == "release" else "PR base API contract compatibility"
    run(label, (lambda: compatible(root, args.baseline, args.baseline_mode)) if args.baseline else None)
    run("deterministic artifact", (lambda: need(files(root) == files(args.repeat), "non-deterministic build")) if args.repeat else None)
    for item in ("physical installed PWA", "manual screen reader", "independent security assessment", "field Core Web Vitals", "production live HTTP verification", "disaster recovery exercise"):
        run(item, None)
    report = {"checks": results, "artifact": {"files": len(files(root)), "bytes": sum(p.stat().st_size for p in root.rglob("*") if p.is_file())}, "status": "FAIL" if any(x["status"] == "FAIL" for x in results) else "PARTIAL"}
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = ["# Release artifact audit", "", "Status: " + report["status"], "",
               "Generated-artifact checks only; not release approval or security/accessibility certification.", "",
               "| Check | Result |", "|---|---|"]
    for result in results:
        summary.append("| " + result["check"] + " | " + result["status"] + " |")
        print(result["status"], result["check"])
    summary.extend(["", "Artifact files: " + str(report["artifact"]["files"]),
                    "Artifact bytes: " + str(report["artifact"]["bytes"]), ""])
    args.report.with_name("release-summary.md").write_text("\n".join(summary), encoding="utf-8")
    return 1 if report["status"] == "FAIL" else 0

if __name__ == "__main__":
    sys.exit(main())
