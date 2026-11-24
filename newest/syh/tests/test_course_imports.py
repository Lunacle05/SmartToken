"""H05：隔离进程验证正式根 YJR、Reference 保留及预载冲突拒绝。"""
import importlib
from importlib.util import find_spec, module_from_spec, spec_from_file_location
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
LLC = ROOT / "llc"
PROBE_LAUNCHER = "import runpy,sys; path=sys.argv.pop(1); runpy.run_path(path, run_name='__main__')"
SCENARIOS = (
    "natural", "official", "preloaded_root", "preloaded_embedded",
    "orphan_embedded_child", "orphan_embedded_leaf", "mixed_namespace", "blocked_package",
)
PATH_ORDERS = {
    "root_llc": (ROOT, LLC), "llc_root": (LLC, ROOT),
    "root_only": (ROOT,), "llc_only": (LLC,), "empty": (),
}


def probe_argv(scenario):
    return [sys.executable, "-B", "-c", PROBE_LAUNCHER,
            str(Path(__file__).resolve()), "--probe", scenario]


def _bind_package(name, directory):
    spec = spec_from_file_location(name, directory / "__init__.py",
                                   submodule_search_locations=[str(directory)])
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _assert_origins(prefix, directory):
    count = 0
    for name, module in tuple(sys.modules.items()):
        if name == prefix or name.startswith(prefix + "."):
            locations = list(getattr(module, "__path__", ()))
            if getattr(module, "__file__", None):
                locations.append(module.__file__)
            assert locations, "模块缺少可验证来源"
            assert all(Path(p).resolve().is_relative_to(directory) for p in locations), "模块来源混用"
            count += 1
    return count


def _check_policy(callback, expected_if):
    model = dict(model_id="h05-synthetic", provider="test", callable=True,
                 input_modalities=["text"], context_window_tokens=8192, supports_tools=False,
                 pricing=dict(input_usd_per_1m=0, output_usd_per_1m=0),
                 quality_scores={"instruction_following": 0.0, "reasoning": 0.4},
                 quality_source="h05-synthetic", price_date="2026-11-18")
    task = dict(dimensions=["instruction_following"], output_type="text")
    policy = dict(minimum_quality={"instruction_following": 0.9, "reasoning": 0.5},
                  allow_unknown_quality=False)
    assert callback(task, model, policy)[0] is expected_if, "IF 政策来源不符"
    task["dimensions"] = ["reasoning", "instruction_following"]
    assert callback(task, model, policy) == (False, "QUALITY_RULE_FAILED"), "其他维度门槛失效"
    return model


def _check_formal(team):
    catalog = importlib.import_module("yjr.src.model_catalog.catalog")
    constraints = importlib.import_module("yjr.src.optimizer.constraints")
    assert team.Catalog is catalog.Catalog and team.is_feasible is constraints.is_feasible
    model = _check_policy(team.is_feasible, True)
    parameters = inspect.signature(team.compose_service).parameters
    assert list(parameters) == ["ly_client", "predictor", "adapter", "models", "base_prompt",
                                "messages_for_prompt", "build_messages", "policy"]
    assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in parameters.values())
    assert parameters["policy"].default is None
    service = team.compose_service(
        ly_client=SimpleNamespace(analyze=lambda request: None),
        predictor=SimpleNamespace(model_ids=[model["model_id"]]),
        adapter=SimpleNamespace(model_id=model["model_id"], count_input_tokens=lambda *args: 0),
        models=[model], base_prompt=lambda *args: "", messages_for_prompt=lambda text: [],
        build_messages=lambda *args: [],
    )
    assert isinstance(service.filter_candidates.__self__, team.Catalog)
    assert service.is_feasible is team.is_feasible
    return {"status": "ROOT_YJR", "yjr_modules_checked": _assert_origins("yjr", ROOT / "yjr"),
            "catalog_file": catalog.__file__, "constraints_file": constraints.__file__,
            "if_nonblocking": True, "reasoning_gate_retained": True,
            "compose_service_signature_unchanged": True, "provider_calls": 0}


def run_probe(scenario):
    assert sys.version_info[:2] == (3, 12) and sys.dont_write_bytecode
    original_path = list(sys.path)
    if scenario == "natural":
        spec = find_spec("syh")
        root_selected = spec is not None and Path(spec.origin).resolve() == ROOT / "syh/__init__.py"
        if not root_selected:
            try:
                importlib.import_module("syh.team_integration")
            except ModuleNotFoundError as error:
                assert error.name in ("syh", "syh.team_integration")
            else:
                raise AssertionError("不可达的正式 SYH 被静默替代")
            assert "syh.team_integration" not in sys.modules
            assert sys.path == original_path
            return {"status": "OFFICIAL_SYH_UNREACHABLE", "fail_closed": True,
                    "reason": "启动者须先选择根 SYH；内嵌 SYH 不提供正式工厂", "provider_calls": 0}
    elif scenario == "reference":
        importlib.import_module("syh")
        importlib.import_module("yjr")
        catalog = importlib.import_module("yjr.src.model_catalog.catalog")
        constraints = importlib.import_module("yjr.src.optimizer.constraints")
        _check_policy(constraints.is_feasible, False)
        assert sys.path == original_path
        return {"status": "EMBEDDED_REFERENCE_RETAINED", "if_gate_retained": True,
                "catalog_file": catalog.__file__, "constraints_file": constraints.__file__,
                "yjr_modules_checked": _assert_origins("yjr", LLC / "yjr"),
                "syh_modules_checked": _assert_origins("syh", LLC / "syh"), "provider_calls": 0}
    else:
        # 只在测试中显式选定正式 SYH；不修改生产启动器或全局搜索顺序。
        _bind_package("syh", ROOT / "syh")
        if scenario == "preloaded_root":
            _bind_package("yjr", ROOT / "yjr")
            importlib.import_module("yjr.src.model_catalog.catalog")
        elif scenario in ("preloaded_embedded", "orphan_embedded_child", "orphan_embedded_leaf"):
            _bind_package("yjr", LLC / "yjr")
            importlib.import_module("yjr.src.model_catalog.catalog")
            if scenario == "orphan_embedded_child":
                del sys.modules["yjr"]
            elif scenario == "orphan_embedded_leaf":
                for name in tuple(sys.modules):
                    if (name == "yjr" or name.startswith("yjr.")) and name != "yjr.src.model_catalog.catalog":
                        del sys.modules[name]
        elif scenario == "mixed_namespace":
            namespace = ModuleType("yjr")
            namespace.__path__ = [str(ROOT / "yjr"), str(LLC / "yjr")]
            sys.modules["yjr"] = namespace
        elif scenario == "blocked_package":
            sys.modules["yjr"] = None
        else:
            assert scenario == "official", "未知探针"

    before = {name: module for name, module in sys.modules.items()
              if name == "yjr" or name.startswith("yjr.")}
    conflict = scenario in ("preloaded_embedded", "orphan_embedded_child", "orphan_embedded_leaf",
                            "mixed_namespace", "blocked_package")
    if conflict:
        try:
            importlib.import_module("syh.team_integration")
        except ImportError as error:
            assert str(error).startswith("OFFICIAL_YJR_IMPORT_CONFLICT:"), "未明确识别导入来源冲突"
        else:
            raise AssertionError("正式入口接受了内嵌或未知来源 YJR")
        after = {name: module for name, module in sys.modules.items()
                 if name == "yjr" or name.startswith("yjr.")}
        assert before == after, "拒绝冲突时不得清理或替换预载模块"
        assert "syh.team_integration" not in sys.modules
        result = {"status": "OFFICIAL_YJR_IMPORT_CONFLICT", "fail_closed": True,
                  "preloaded_modules_unchanged": True, "provider_calls": 0}
    else:
        result = _check_formal(importlib.import_module("syh.team_integration"))
        assert all(sys.modules.get(name) is module for name, module in before.items())
    assert sys.path == original_path, "导入修改了全局搜索顺序"
    result.update(scenario=scenario, sys_path_unchanged=True, dont_write_bytecode=True)
    return result


if __name__ == "__main__":
    assert len(sys.argv) == 3 and sys.argv[1] == "--probe"
    print(json.dumps(run_probe(sys.argv[2]), ensure_ascii=True, sort_keys=True))
else:
    import pytest

    @pytest.mark.skipif(sys.version_info[:2] != (3, 12),
                        reason="H05 import isolation is pinned to supported Python 3.12; run on Windows project venv")
    @pytest.mark.parametrize("cwd_name", ("root", "llc", "logs"))
    @pytest.mark.parametrize("path_order", tuple(PATH_ORDERS))
    @pytest.mark.parametrize("scenario", SCENARIOS)
    def test_formal_root_yjr_or_explicit_fail_closed(cwd_name, path_order, scenario, tmp_path):
        env = os.environ.copy()
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
                   PYTHONPATH=os.pathsep.join(map(str, PATH_ORDERS[path_order])),
                   TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path))
        cwd = {"root": ROOT, "llc": LLC, "logs": tmp_path}[cwd_name]
        process = subprocess.run(probe_argv(scenario), cwd=cwd, env=env, capture_output=True,
                                 text=True, encoding="utf-8", timeout=30)
        assert process.returncode == 0, "H05 子进程探针失败（不回显数据或局部变量）"
        result = json.loads(process.stdout)
        expected = ("ROOT_YJR" if scenario in ("natural", "official", "preloaded_root")
                    else "OFFICIAL_YJR_IMPORT_CONFLICT")
        if scenario == "natural" and result["status"] == "OFFICIAL_SYH_UNREACHABLE":
            assert result["fail_closed"]
        else:
            assert result["status"] == expected
        assert result["provider_calls"] == 0

    @pytest.mark.skipif(sys.version_info[:2] != (3, 12),
                        reason="H05 embedded import isolation requires supported Python 3.12")
    def test_embedded_reference_keeps_its_original_policy(tmp_path):
        env = os.environ.copy()
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONPATH=str(LLC),
                   TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path))
        process = subprocess.run(probe_argv("reference"), cwd=LLC, env=env, capture_output=True,
                                 text=True, encoding="utf-8", timeout=30)
        assert process.returncode == 0, "Reference 隔离验证失败"
        result = json.loads(process.stdout)
        assert result["status"] == "EMBEDDED_REFERENCE_RETAINED"
        assert result["if_gate_retained"] and result["provider_calls"] == 0
