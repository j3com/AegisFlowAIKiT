"""Choose project-local build presets from the existing toolchain."""
import hashlib
import json
import re
from common.environment import KIT
from common.file_ops import safe

TOOLS = KIT/"templates/deploy"


def preset(root, stack):
    def exists(path):
        return safe(root, path).is_file()
    if stack == "android" or exists("app/src/main/AndroidManifest.xml"):
        return "android"
    if stack == "robot" and ((root/"src").is_dir() or exists("package.xml")):
        return "ros2"
    if exists("package.json"):
        return "web"
    if exists("pom.xml"):
        return "maven"
    if exists("gradlew") or exists("gradlew.bat"):
        return "gradle"
    if list(root.glob("*.csproj")) or list(root.glob("*.sln")):
        return "dotnet"
    if exists("pyproject.toml") or exists("setup.py"):
        return "python"
    if stack == "embedded":
        return "embedded"
    if exists("CMakeLists.txt"):
        return "cmake"
    if exists("Dockerfile"):
        return "docker"
    if exists("go.mod"):
        return "go"
    if exists("Cargo.toml"):
        return "rust"
    return {"web": "web", "robot": "ros2"}.get(stack, "custom")


def governance_declaration(stack, mode, profile, roles=()):
    minimum = "L3" if {stack, profile} & {"robot","embedded"} else "L0"
    verifier = (KIT/"templates/verify.py").read_text(encoding="utf-8").replace("__STACK__", stack)
    declaration = {"format": 52, "stack": stack, "mode": mode, "minimum_risk": minimum,
                   "verify_sha256": hashlib.sha256((verifier.rstrip()+"\n").encode()).hexdigest()}
    if profile:
        declaration["profile"] = profile
    if roles:
        declaration["roles"] = sorted(roles)
    return declaration


def scaffold(plan, stack, mode, profile, roles=()):
    root = plan.root
    product = re.sub(r"[^a-zA-Z0-9._-]+", "-", root.name).strip(".-_")[:60]
    if product != root.name:
        product = (product or "project") + "-" + hashlib.sha256(root.name.encode()).hexdigest()[:10]
    data = json.loads((TOOLS/"presets.json").read_text(encoding="utf-8"))
    kind = preset(root, stack)
    env = {"type": "files", "product": product, "root": "REPLACE_WITH_ABSOLUTE_PATH",
           "stage": "production", "protected": True, "attempts": 2, "checks": []}
    settings = {"product": product, "preset": kind, **data[kind]}
    if kind == "android":
        settings.update(certificate_sha256="", application_id="")
    if kind == "web":
        if safe(root, "pnpm-lock.yaml").exists():
            settings["commands"] = [["pnpm", "run", "build"]]
        elif safe(root, "yarn.lock").exists():
            settings["commands"] = [["yarn", "build"]]
    if kind == "maven" and safe(root, "mvnw").is_file():
        settings["commands"][0][0] = "./mvnw"
    declaration = governance_declaration(stack, mode, profile, roles)
    minimum = declaration["minimum_risk"]
    rel = "deploy/config/governance.json"
    plan.put(rel, json.dumps(declaration, indent=2), "shipping")
    if json.loads(plan.get(rel)) != declaration:
        plan.log("WARN", "治理声明存在手改，请合并 deploy/config/governance.json")
    custom = plan.get("deploy/config/quality.json")
    if custom:
        from templates.deploy.risk import policy_issues
        actual = json.loads(custom.decode("utf-8-sig"))
        for issue in policy_issues(declaration, actual):
            plan.log("WARN", issue + "。已保留 quality.json，请合并后再验证")
    examples = {
        "build": settings,
        "trace": {"format": 1, "product": product, "version": "1.2.3",
                  "trace": [{"criterion": "AC-001", "requirement": "REQ-001", "decision": "ADR-003",
                             "task": "TASK-015", "test": "TEST-028", "acceptance": "重连后只显示新回读"}],
                  "tests": {"TEST-028": {"ids": [".:test_sample.Case.test_case"]}}},
        "quality": {"mode": mode, "minimum_risk": minimum,
                    "performance_required": False, "commands": {}},
        "deploy": {"environments": {"local": env}},
        "delivery": {"dependencies": [], "examples": [], "manuals": [], "evidence": [], "changes": []},
        "adapters": {
            "android": dict(type="adb", product=product, serial="", application_id="", certificate_sha256=""),
            "linux": dict(env, type="systemd", unit="my-product.service",
                          checks=[{"type": "http", "url": "http://127.0.0.1:8080/health", "contains": "ok"}]),
            "web": dict(env, type="nginx", unit="nginx", checks=[{"type": "tcp", "host": "127.0.0.1", "port": 80}]),
            "containers": dict(env, type="compose", project="my-product", compose_file="compose.yaml", services=[]),
            "jetson": dict(type="ssh", product=product, host="", script="/opt/ai-kit/deploy.py",
                           config="/etc/ai-kit/site.json", environment="linux"),
        },
    }
    for path in TOOLS.iterdir():
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            if path.name == "delivery.py" and "documents" in plan.config:
                from common.documents import tools
                text = tools(plan.config["documents"]["profile"])["deploy/delivery.py"]
            plan.put("deploy/" + path.name, text, "shipping")
    if "documents" in plan.config:
        from common.documents import initialize
        initialize(plan, product, stack, profile, roles)
    for name, value in examples.items():
        plan.put(f"deploy/config/{name}.example.json", json.dumps(value, ensure_ascii=False, indent=2), "shipping")
    for name, action in {"check_environment": "check", "health_check": "verify",
                         "rollback": "rollback", "uninstall": "uninstall"}.items():
        plan.put(f"deploy/{name}.py", f'''import sys
sys.dont_write_bytecode = True
from deploy import entry, main


if __name__ == "__main__":
    raise SystemExit(main(lambda: entry("{action}")))
''', "shipping")
    for item in (".ai-output/", "deploy/config/deploy.json", "deploy/__pycache__/", "deploy/offline/"):
        plan.ignore(item)
