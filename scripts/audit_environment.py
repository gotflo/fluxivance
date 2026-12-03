"""Inventaire Windows de phase 1. Exécuter avec Python et le paquet packaging."""

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from packaging.specifiers import SpecifierSet
from packaging.tags import compatible_tags, cpython_tags
from packaging.utils import parse_wheel_filename

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports/data_audit/environnement.json"
VENV = ".venv/Scripts/python.exe"
PKGS = ("alembic apscheduler psycopg psycopg-binary sqlalchemy fastapi httpx pydantic pandas tzdata pytest "
        "torch chronos-forecasting timesfm peft scikit-learn lightgbm xgboost mlflow transformers "
        "langgraph llama-cpp-python playwright").split()
ML = "torch chronos-forecasting timesfm peft scikit-learn lightgbm xgboost mlflow transformers langgraph llama-cpp-python".split()
PACKAGE_PROBE = """import sys,json,importlib.metadata as m
ds = {d.metadata.get('Name', '').lower().replace('_','-'):d.version for d in m.distributions()}
print(json.dumps({'python':sys.version.split()[0],'packages':{k:ds.get(k) for k in sys.argv[1:]}}))"""


def utc():
    return datetime.now(timezone.utc).isoformat()


def command(args, environment=None, encoding="utf-8"):
    report = {"argv": args, "started_at": utc()}
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", **(environment or {})}
    try:
        done = subprocess.run(args, capture_output=True, env=env, cwd=ROOT, timeout=90)
        def decode(data):
            return data.decode(encoding, errors="replace").strip().replace(str(Path.home()), "%USERPROFILE%")
        report.update(exit_code=done.returncode, stdout=decode(done.stdout), stderr=decode(done.stderr))
    except FileNotFoundError:
        report["error"] = "Exécutable absent du PATH ou du chemin local indiqué."
    except subprocess.TimeoutExpired:
        report["error"] = "Délai de 90 secondes dépassé."
    report["finished_at"] = utc()
    return report


def pypi(name, target, tags, version=None):
    version_path = f"/{version}" if version else ""
    url = f"https://pypi.org/pypi/{name}{version_path}/json"
    result = {"url": url, "checked_at": utc()}
    try:
        request = Request(url, headers={"User-Agent": "Fluxivance/6.0 environment audit"})
        with urlopen(request, timeout=20) as response:
            body = response.read(48 * 1024**2 + 1)
            if len(body) > 48 * 1024**2:
                raise ValueError("Réponse supérieure à 48 Mio")
            result.update(http=response.status, metadata_sha256=hashlib.sha256(body).hexdigest())
        record = json.loads(body)
        info = record["info"]
        wheels = []
        for upload in record["urls"]:
            if upload["yanked"] or upload["packagetype"] != "bdist_wheel":
                continue
            if parse_wheel_filename(upload["filename"])[3] & tags:
                wheels.append(upload["filename"])
        result.update(version=info["version"], requires_python=info["requires_python"],
                      target_python_accepted=SpecifierSet(info["requires_python"] or "").contains(target),
                      windows_312_wheels=wheels,
                      versioned_metadata_url=f"https://pypi.org/pypi/{name}/{info['version']}/json")
    except (OSError, ValueError, KeyError) as error:
        result["error"] = str(error)
    return result


def main():
    result = {"started_at": utc(), "commands": {}}
    cmds = result["commands"]
    powershell = ["pwsh", "-NoProfile", "-Command"]
    for key, query in {
        "os_memory": "Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,TotalVisibleMemorySize,FreePhysicalMemory",
        "cpu": "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors",
        "docker_service": "Get-Service com.docker.service,docker -ErrorAction SilentlyContinue | Select-Object Name,Status",
    }.items():
        cmds[key] = command(powershell + [f"$r=@({query}); ConvertTo-Json -InputObject $r -Compress"])
    result["project_volume_bytes"] = dict(shutil.disk_usage(ROOT)._asdict())
    for key, args in {
        "py_launcher": ["py", "-0"], "git": ["git", "--version"], "node": ["node", "--version"],
        "npm": ["npm.cmd", "--version"], "docker": ["docker", "version"],
        "compose": ["docker", "compose", "version"], "compose_legacy": ["docker-compose", "version"],
        "uv": ["data/tooling/uv/bin/uv.exe", "--version"], "nvcc": ["nvcc", "--version"],
        "pg_client": ["data/tooling/pgsql/bin/psql.exe", "--version"],
        "pg_ready": ["data/tooling/pgsql/bin/pg_isready.exe", "-h", "127.0.0.1", "-p", "55432"],
        "gpu": ["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.used,compute_cap", "--format=csv"],
        "native_cuda_test": [VENV, "-X", "utf8", "scripts/audit_cuda.py"],
        "ollama": ["ollama","--version"], "llama_cpp": ["llama-cli","--version"],
    }.items():
        cmds[key] = command(args)
    for key, args in {"wsl_status":["wsl","--status"], "wsl_distributions":["wsl","--list","--verbose"]}.items():
        cmds[key] = command(args, encoding="utf-16-le")
    for name, exe in {"path_python":["python"], "system_310":["py","-3.10"], "system_311":["py","-3.11"],
                      "system_313":["py","-3.13"], "project_venv":[VENV]}.items():
        cmds[name] = command([*exe, "-c", PACKAGE_PROBE, *PKGS])
    cmds["torch_cpu_test"] = command(["py", "-3.10", "-c", "import torch,json; "
        "v=torch.tensor([17,25],device='cpu'); s=v.sum().item(); assert s==42; "
        "print(json.dumps(dict(torch=torch.__version__, device=str(v.device), result=s, "
        "cuda_build=torch.version.cuda,cuda_available=torch.cuda.is_available())))"])
    cmds["venv_imports"] = command([VENV,"-c","import alembic,apscheduler,httpx,psycopg,pydantic,sqlalchemy; "
        "from zoneinfo import ZoneInfo; print(ZoneInfo('America/Toronto').key)"])
    cmds["pg_server"] = command(["data/tooling/pgsql/bin/psql.exe","-XAt","-w","-h","127.0.0.1",
        "-p","55432","-U","fluxivance_worker","-d","fluxivance","-c",
        "SELECT current_setting('server_version'), current_setting('server_encoding'), "
        "current_setting('TimeZone'), current_setting('listen_addresses');"],
        {"PGPASSFILE":str(ROOT / "data/local/pgpass"), "PGCONNECT_TIMEOUT":"5"})
    result["frontend_manifest_at_root"] = (ROOT / "package.json").is_file()
    target = json.loads(cmds["project_venv"]["stdout"])["python"]
    tags = set(cpython_tags((3,12), ["cp312"], ["win_amd64"])) | set(compatible_tags((3,12), "cp312", ["win_amd64"]))
    result["pypi_windows_amd64_python_312"] = {name:pypi(name, target, tags) for name in ML}
    result["timesfm_25_client"] = pypi("timesfm", target, tags, version="2.0.2")
    result["finished_at"] = utc()
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
