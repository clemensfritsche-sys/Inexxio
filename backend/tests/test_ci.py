"""**Die CI prüft, was sie verspricht** – ein Wächter, der nur lokal läuft, ist keiner.

Die Prüfungen stehen EINMAL in ``quality.yml``; ausgerollt wird über ``deploy.yml``, und
jeder Job, der ausrollt, hängt am Gate.
"""

import pathlib

import pytest
import yaml

from tests import parts

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def _load(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _needs(job: dict) -> set[str]:
    needs = job.get("needs") or []
    return {needs} if isinstance(needs, str) else set(needs)


def _upstream(jobs: dict, name: str) -> set[str]:
    seen: set[str] = set()
    todo = [name]
    while todo:
        for dep in _needs(jobs[todo.pop()]):
            if dep not in seen:
                seen.add(dep)
                todo.append(dep)
    return seen


def _runs(job: dict) -> str:
    return "\n".join(s.get("run", "") for s in job.get("steps", []))


def test_every_deploy_waits_for_the_one_gate():
    """Bug-Formen: ein Deploy ohne Gate; ein ausrollender Job, der nicht auf das Gate wartet;
    eigene Prüfungen neben dem Gate; Prod ohne Freigabe. Das Gate steht in ``deploy.yml`` und
    läuft dort **gleichzeitig mit dem Build** – nur das Ausrollen wartet darauf."""
    jobs = _load("deploy.yml")["jobs"]
    gates = {j for j, d in jobs.items() if d.get("uses") == "./.github/workflows/quality.yml"}
    assert len(gates) == 1, "deploy.yml ruft das Gate nicht genau einmal auf."
    for job, d in jobs.items():
        if "gcloud run deploy" in _runs(d) or "firebase deploy" in _runs(d):
            assert gates & _upstream(jobs, job), f"«{job}» rollt aus, ohne auf das Gate zu warten."
    for name in ("deploy-dev.yml", "deploy-prod.yml"):
        caller = _load(name)["jobs"]
        assert any(d.get("uses") == "./.github/workflows/deploy.yml" for d in caller.values()), \
            f"{name} rollt nicht über deploy.yml aus."
        assert not [j for j, d in caller.items() if "pytest" in _runs(d)], name
    prod = _load("deploy-prod.yml")["jobs"]
    assert any(d.get("environment") == "production" for j, d in prod.items()
               if j in _upstream(prod, "deploy")), "Prod rollt ohne Freigabe aus."


def test_the_rollout_uses_a_build_made_before_anything_went_out():
    """Bug-Formen: das Backend rollt aus, bevor der Build steht (ein Build-Fehler wäre ein
    Teil-Deploy); das Hosting baut selbst noch einmal statt die geprüfte Ausgabe zu nehmen."""
    jobs = _load("deploy.yml")["jobs"]
    builds = {j for j, d in jobs.items() if "npm run build" in _runs(d)}
    assert len(builds) == 1, f"Gebaut wird in {sorted(builds)} – genau einmal."
    for job, d in jobs.items():
        if "gcloud run deploy" in _runs(d) or "firebase deploy" in _runs(d):
            assert builds & _upstream(jobs, job), f"«{job}» rollt aus, bevor gebaut ist."


def test_the_backend_tests_run_against_a_required_database():
    """Ohne Datenbank übersprangen sich Prüfungen lautlos, und der Job blieb grün.
    Bug-Formen: keine DATABASE_URL; kein ``INEXXIO_REQUIRE_DB``; kein ``-rs``."""
    steps = [s for job in _load("quality.yml")["jobs"].values()
             for s in job.get("steps", []) if "pytest" in s.get("run", "")]
    assert len(steps) == 1, "pytest läuft nicht genau einmal im Gate."
    env = steps[0].get("env", {})
    assert "DATABASE_URL" in env, "Der Test-Schritt bekommt keine DATABASE_URL."
    assert str(env.get("INEXXIO_REQUIRE_DB")) == "1", "Die Datenbank ist nicht Pflicht."
    assert "-rs" in steps[0]["run"], "Skips laufen ohne Grund durch (-rs fehlt)."


def _missing(gate: list[str]) -> set[str]:
    """Testdateien, die in keinem dieser Teile laufen."""
    ran = set().union(*(parts.files_of(p) for p in gate))
    return {p.name for p in set(parts.all_files()) - ran}


def test_the_parts_of_the_gate_run_every_test_file():
    """Bug-Formen: ein Teil fehlt in ``quality.yml``; der Schritt reicht den Teil nicht weiter (dann
    liefe alles doppelt); eine Datei gehört zu keinem oder zu zwei Teilen."""
    job = next(j for j in _load("quality.yml")["jobs"].values() if "pytest" in _runs(j))
    gate = job["strategy"]["matrix"]["part"]
    step = next(s for s in job["steps"] if "pytest" in s.get("run", ""))
    assert step["env"]["INEXXIO_TEST_PART"] == "${{ matrix.part }}"
    assert _missing(gate) == set()
    assert sum(len(parts.files_of(p)) for p in gate) == len(parts.all_files()), "Eine Datei läuft doppelt."
    assert _missing(gate[1:]), "Fehlt ein Teil, fällt es hier nicht auf."
    for wrong in ("0/2", "3/2", "1", "a/b"):
        with pytest.raises(ValueError):
            parts.files_of(wrong)


def test_the_gate_checks_frontend_lint_build_and_python():
    """Bug-Formen: Lint/Build/ruff fehlen im Gate; ``npm install`` statt ``npm ci``
    (nicht reproduzierbar); ruff mit mehr als den F-Regeln (Stil statt Fehler)."""
    runs = "\n".join(_runs(j) for j in _load("quality.yml")["jobs"].values())
    for cmd in ("npm ci", "npm run type-check", "npm run lint", "npm test",
                "npm run build", "ruff check", "export-erp.mjs --check"):
        assert cmd in runs, f"Das Gate führt «{cmd}» nicht aus."
    for path in sorted(WORKFLOWS.glob("*.yml")):
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines()
                 if "npm install" in ln and " -g " not in ln]
        assert not lines, f"{path.name}: «npm install» statt «npm ci»: {lines}"
    ruff = (ROOT / "backend" / "ruff.toml").read_text(encoding="utf-8")
    assert 'select = ["F"]' in ruff, "ruff prüft nicht (nur) die F-Regeln."
