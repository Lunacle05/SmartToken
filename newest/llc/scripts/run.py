"""Portable, local-only recommendation launcher; diagnostics need only Python."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
PATH_DEFAULTS = {
    "SMARTTOKEN_PLANNER_DIR": "artifacts/planner-coverage-midpoint",
    "SMARTTOKEN_PREDICTOR_DIR": "artifacts/token_predictor/no-labels",
    "SMARTTOKEN_ENCODER_PATH": "artifacts/encoder",
    "SMARTTOKEN_CALIBRATION_PATH": "artifacts/token_calibration/empirical.json",
    "SMARTTOKEN_OFFLINE_BUNDLE": "syh/data/offline/bundle.json",
    "SMARTTOKEN_PUBLIC_QUALITY_PATH": "syh/data/public_quality.json",
}
ENV_KEYS = set(PATH_DEFAULTS) | {
    "SMARTTOKEN_LLC_ROOT", "SMARTTOKEN_PYTHON", "SMARTTOKEN_NODE",
    "SMARTTOKEN_RECOMMENDATION_PORT", "SMARTTOKEN_RECOMMENDATION_OBJECTIVE",
    "SMARTTOKEN_API_KEY", "SMARTSPACE_ACCESS_PASSWORD", "PORT", "PLAN_ONLY",
    "SMARTTOKEN_OCR_LANGUAGES", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
}


def load_env_file(path):
    """Read literal KEY=value entries, with quotes/comments but no evaluation."""
    if not path.exists():
        return {}
    values = {}
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)", line)
        if not match:
            raise ValueError(f"Invalid env assignment on line {number}; use KEY=value.")
        key, value = match.groups()
        if value.startswith(("'", '"')):
            quote = value[0]
            closing = value.find(quote, 1)
            if closing == -1 or (value[closing + 1:].strip() and not value[closing + 1:].lstrip().startswith("#")):
                raise ValueError(f"Invalid quoted env value on line {number}.")
            value = value[1:closing]
        else:
            value = re.sub(r"\s+#.*$", "", value).rstrip()
        if key in ENV_KEYS:
            values[key] = value
    return values


def resolved_path(value, root):
    path = Path(value).expanduser()
    return str((path if path.is_absolute() else root / path).resolve())


def port_value(env, name, default):
    value = env.get(name) or default
    if not re.fullmatch(r"[0-9]+", value) or not 1 <= int(value) <= 65535:
        raise ValueError(f"{name} must be an integer from 1 to 65535.")
    return str(int(value))


def prepare_runtime(root, env_file=None, environ=None):
    root = Path(root).resolve()
    env_file = Path(env_file) if env_file is not None else root / "config/recommendation.env"
    env = load_env_file(env_file)
    env.update(os.environ if environ is None else environ)
    root = Path(resolved_path(env.get("SMARTTOKEN_LLC_ROOT") or str(root), root))
    env["SMARTTOKEN_LLC_ROOT"] = str(root)
    for name, default in PATH_DEFAULTS.items():
        env[name] = resolved_path(env.get(name) or default, root)
    api_port = port_value(env, "SMARTTOKEN_RECOMMENDATION_PORT", "8211")
    web_port = port_value(env, "PORT", "6006")
    env.update({
        "SMARTTOKEN_RECOMMENDATION_PORT": api_port, "PORT": web_port,
        "HOST": "127.0.0.1", "PLAN_ONLY": "1", "SMARTTOKEN_PLAN_ONLY": "1",
        "SMARTTOKEN_MODE": "ml", "SMARTTOKEN_DEVICE": "cpu",
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        "SYH_RECOMMENDATION_SERVICE_URL": f"http://127.0.0.1:{api_port}/api/v1/recommendations",
    })
    env.setdefault("OMP_NUM_THREADS", "2")
    env.setdefault("OPENBLAS_NUM_THREADS", "2")
    # An inherited legacy execution setup must not turn this release into a runner.
    for name in list(env):
        if name.startswith(("LLM_", "EXECUTION_")) or name in {
            "SMARTSPACE_ALLOW_UNAUTHENTICATED", "SYH_RUN_SERVICE_URL",
            "ML_PLAN_SERVICE_URL", "DL_TOKEN_SERVICE_URL", "DL_MODEL_POOL_SERVICE_URL",
            "SYH_ROUTES_SERVICE_URL", "SYH_OFFLINE_SERVICE_BASE_URL",
        }:
            env.pop(name)
    return {
        "root": root, "env_file": env_file.resolve(), "env": env,
        "api_command": [env.get("SMARTTOKEN_PYTHON") or sys.executable, "-m", "uvicorn",
                        "syh.recommendation_factory:create_application", "--factory",
                        "--host", "127.0.0.1", "--port", api_port],
        "web_command": [env.get("SMARTTOKEN_NODE") or "node", str(root / "llm/server/index.js")],
    }


def diagnostics(runtime, command=None):
    env = runtime["env"]
    result = {
        "plan_only": True,
        "execution_enabled": False,
        "cwd": str(runtime["root"]),
        "env_file": str(runtime["env_file"]),
        "paths": {name: env[name] for name in ("SMARTTOKEN_LLC_ROOT", *PATH_DEFAULTS)},
        "api_url": f"http://127.0.0.1:{env['SMARTTOKEN_RECOMMENDATION_PORT']}",
        "web_url": f"http://127.0.0.1:{env['PORT']}/",
        "offline_model_loading": True,
    }
    if command is not None:
        result["command"] = runtime[command + "_command"]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("config", "api", "web"))
    parser.add_argument("--env-file", type=Path, help="Literal env file; default: llc/config/recommendation.env")
    parser.add_argument("--dry-run", action="store_true", help="Print non-secret launch settings; do not start a service")
    args = parser.parse_args(argv)
    try:
        runtime = prepare_runtime(ROOT, args.env_file)
        if args.command == "config" or args.dry_run:
            print(json.dumps(diagnostics(runtime, None if args.command == "config" else args.command), indent=2))
            return 0
        if args.command == "web" and not runtime["env"].get("SMARTSPACE_ACCESS_PASSWORD", "").strip():
            raise ValueError("Set SMARTSPACE_ACCESS_PASSWORD in the environment or config/recommendation.env before starting web.")
        return subprocess.run(runtime[args.command + "_command"], cwd=runtime["root"], env=runtime["env"], check=False).returncode
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except OSError:
        print("Cannot read configuration or start the requested executable; check paths and installation.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
