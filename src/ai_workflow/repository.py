"""Read workflow registrations without executing Agent or platform actions."""
from __future__ import annotations

import json
from pathlib import Path
import re
from . import capabilities

NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EFFECTS = {"read", "code", "remote-write", "build", "deploy", "release"}
MODES = {
    "feature": "DEMAND_DELIVERY",
    "bugfix": "DEMAND_DELIVERY",
    "review": "MR_CLOSURE",
    "release": "DEPLOY_VALIDATE",
    "read-only": "READ_ONLY",
}


def strings(value, label: str, *, nonempty: bool = False) -> list[str]:
    if (not isinstance(value, list)
            or any(not isinstance(item, str) or not item.strip() for item in value)):
        raise ValueError(f"{label} 必须是字符串列表")
    if len(set(value)) != len(value):
        raise ValueError(f"{label} 存在重复项")
    if nonempty and not value:
        raise ValueError(f"{label} 不能为空")
    return value


def object_value(value, label: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{label} 必须是 JSON 对象")
    return value


def identifier(value, label: str) -> str:
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError(f"{label} 必须是小写连字符名称")
    return value


class WorkflowRepository:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()

    def _load(self, path: Path):
        if not path.resolve().is_relative_to(self.root):
            raise ValueError(f"注册文件超出仓库：{path.name}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _contract(self, value, label: str) -> None:
        if not isinstance(value, str) or not value:
            raise ValueError(f"{label} 必须是仓库相对文件路径")
        relative = Path(value.split("#", 1)[0])
        if relative.is_absolute() or ".." in relative.parts or "\\" in value:
            raise ValueError(f"{label} 必须是仓库相对文件路径：{value}")
        target = (self.root / relative).resolve()
        if not target.is_relative_to(self.root) or not target.is_file():
            raise ValueError(f"{label} 不存在或超出仓库：{value}")

    @staticmethod
    def _schema(value, label: str) -> dict:
        value = object_value(value, label)
        if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
            raise ValueError(f"{label} 需要 schema_version: 1")
        return value

    def _validate_workflow(self, workflow: dict) -> None:
        if workflow.get("id") != "ai-development":
            raise ValueError("工作流 id 必须是 ai-development")
        skills = object_value(workflow.get("skills"), "skills")
        if not skills:
            raise ValueError("skills 不能为空")
        for name, value in skills.items():
            identifier(name, "Skill 名称")
            skill = object_value(value, f"skills.{name}")
            if skill.get("role") not in ("core", "domain", "platform", "extension"):
                raise ValueError(f"skills.{name}.role 必须是 core/domain/platform/extension")
            if skill.get("path") != f"skills/{name}/SKILL.md":
                raise ValueError(f"skills.{name}.path 必须指向唯一维护源")
            self._contract(skill["path"], f"skills.{name}.path")
        entrypoint = identifier(workflow.get("entrypoint"), "entrypoint")
        self._skill_names([entrypoint], skills, "core", "entrypoint")
        stages = workflow.get("stages")
        if not isinstance(stages, list) or not stages:
            raise ValueError("stages 必须是非空列表")
        stage_ids = []
        for value in stages:
            stage = object_value(value, "stage")
            name = identifier(stage.get("id"), "stage.id")
            stage_ids.append(name)
            if not isinstance(stage.get("title"), str) or not stage["title"].strip():
                raise ValueError(f"stage.{name}.title 不能为空")
            self._skill_names(strings(stage.get("skills"), f"stage.{name}.skills", nonempty=True),
                              skills, "core", f"stage.{name}")
            self._skill_names(strings(stage.get("optional_skills"), f"stage.{name}.optional_skills"),
                              skills, "core", f"stage.{name}")
            effects = strings(stage.get("effects"), f"stage.{name}.effects", nonempty=True)
            if not set(effects) <= EFFECTS:
                raise ValueError(f"stage.{name} 存在未知 effects")
            self._contract(stage.get("contract"), f"stage.{name}.contract")
        strings(stage_ids, "stage.id")
        modes = object_value(workflow.get("modes"), "modes")
        if set(modes) != set(MODES):
            raise ValueError("modes 必须定义 feature/bugfix/review/release/read-only")
        by_id = {stage["id"]: stage for stage in stages}
        for name, value in modes.items():
            mode = object_value(value, f"modes.{name}")
            if mode.get("delivery_mode") != MODES[name]:
                raise ValueError(f"modes.{name}.delivery_mode 必须是 {MODES[name]}")
            selected = strings(mode.get("stages"), f"modes.{name}.stages", nonempty=True)
            if not set(selected) <= set(stage_ids):
                raise ValueError(f"modes.{name} 引用了未知阶段")
            if selected[0] != "intake" or selected[-1] != "close":
                raise ValueError(f"modes.{name} 必须从 intake 开始并以 close 结束")
            positions = [stage_ids.index(stage) for stage in selected]
            if positions != sorted(positions):
                raise ValueError(f"modes.{name} 阶段顺序错误")
            effects = {effect for stage in selected for effect in by_id[stage]["effects"]}
            if name == "read-only" and effects != {"read"}:
                raise ValueError("read-only 模式只能包含 read 阶段")
            if name == "release" and "code" in effects:
                raise ValueError("release 模式不能隐含代码修改")
            if name == "bugfix" and "diagnose" not in selected:
                raise ValueError("bugfix 模式必须包含 diagnose 阶段")
        capabilities.validate(self, workflow, strings, object_value, identifier, EFFECTS)

    @staticmethod
    def _skill_names(names: list[str], skills: dict, role: str, label: str) -> None:
        for name in names:
            if name not in skills or skills[name]["role"] != role:
                raise ValueError(f"{label} 引用了未知或非 {role} Skill：{name}")

    def _validate_adapter(self, adapter: dict, name: str, workflow: dict) -> None:
        identifier(name, "适配器名称")
        if adapter.get("id") != name:
            raise ValueError(f"{name}.json 的 id 必须与文件名一致")
        if not isinstance(adapter.get("description"), str) or not adapter["description"].strip():
            raise ValueError(f"{name}.description 不能为空")
        supported = strings(adapter.get("supported_modes"), f"{name}.supported_modes", nonempty=True)
        if not set(supported) <= set(workflow["modes"]):
            raise ValueError(f"{name} 引用了未知模式")
        stages = {stage["id"] for stage in workflow["stages"]}
        read_stages = set(workflow["modes"]["read-only"]["stages"])
        for field in ("bindings", "optional_bindings"):
            bindings = object_value(adapter.get(field), f"{name}.{field}")
            for stage, names in bindings.items():
                if stage not in stages:
                    raise ValueError(f"{name}.{field} 引用了未知阶段：{stage}")
                names = strings(names, f"{name}.{field}.{stage}", nonempty=True)
                self._skill_names(names, workflow["skills"], "platform", f"{name}.{field}.{stage}")
                if "read-only" in supported and stage in read_stages:
                    raise ValueError(f"{name} 不能向只读阶段绑定平台动作 Skill：{stage}")
        strings(adapter.get("external_tools"), f"{name}.external_tools")
        for field, valid in (("capabilities", set(workflow.get("capabilities", {}))),
                             ("supported_categories", set(workflow.get("categories", {})))):
            values = strings(adapter.get(field, []), f"{name}.{field}")
            if not set(values) <= valid:
                raise ValueError(f"{name}.{field} 引用了未知注册")
        for cap in adapter.get("capabilities", []):
            if not set(adapter.get("supported_categories", [])) <= set(workflow["capabilities"][cap]["categories"]):
                raise ValueError(f"{name} 能力与分类不兼容：{cap}")
        self._contract(adapter.get("contract"), f"{name}.contract")

    def _registrations(self) -> tuple[dict, dict]:
        workflow = self._schema(self._load(self.root / "workflows/ai-development.json"), "工作流")
        self._validate_workflow(workflow)
        paths = sorted((self.root / "adapters").glob("*.json"))
        if not paths:
            raise ValueError("缺少 adapters/*.json")
        adapters = {}
        for path in paths:
            adapter = self._schema(self._load(path), path.name)
            self._validate_adapter(adapter, path.stem, workflow)
            adapters[path.stem] = adapter
        return workflow, adapters

    def check(self) -> list[str]:
        try:
            self._registrations()
        except (OSError, ValueError) as exc:
            return [f"注册校验失败：{exc}"]
        return []

    def plan(self, mode: str = "feature", adapter: str = "local",
             category: str | None = None, scope: str | None = None,
             asset: str | None = None) -> dict:
        try:
            registrations = self._registrations()
        except OSError as exc:
            raise ValueError(f"注册读取失败：{exc}") from exc
        return self._plan(*registrations, mode, adapter, category, scope, asset)

    @staticmethod
    def _plan(workflow, adapters, mode, adapter, category, scope, asset):
        for name, value in (("mode", mode), ("adapter", adapter),
                            ("category", category), ("scope", scope), ("asset", asset)):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} 必须是非空字符串")
        if mode not in workflow["modes"]:
            raise ValueError(f"未知任务模式：{mode}")
        if adapter not in adapters:
            raise ValueError(f"未知适配器：{adapter}")
        selected = adapters[adapter]
        categories = workflow.get("categories", {})
        if category is not None and category not in categories:
            raise ValueError(f"未知工作分类：{category}")
        if category is None and adapter == "data":
            raise ValueError("data 适配器需要明确 charts 工作分类")
        if category and category not in selected.get("supported_categories", list(categories)):
            raise ValueError(f"适配器 {adapter} 不支持分类 {category}")
        if scope is not None and scope not in capabilities.SCOPES:
            raise ValueError(f"未知交付范围：{scope}")
        if scope == "LOCAL_PACKAGE" and mode not in ("feature", "bugfix"):
            raise ValueError("LOCAL_PACKAGE 仅适用于 feature/bugfix；不能替代审核、发布或严格只读")
        if scope is not None and mode == "read-only":
            raise ValueError("read-only 不接受写入交付范围")
        if mode == "release" and scope is not None and scope != "RELEASE":
            raise ValueError("release 模式需要 RELEASE 范围")
        if scope == "RELEASE" and mode != "release":
            raise ValueError("RELEASE 范围需要 release 模式")
        profile = categories.get(category, {})
        if asset is not None and asset not in profile.get("assets", {}):
            raise ValueError(f"分类 {category} 不支持资产范围：{asset}")
        if mode not in selected["supported_modes"]:
            raise ValueError(f"适配器 {adapter} 不支持模式 {mode}")
        stages_by_id = {stage["id"]: stage for stage in workflow["stages"]}
        entrypoint = profile.get("entrypoint", workflow["entrypoint"])
        stage_contracts = profile.get("stage_contracts", {})
        stages = []
        required = [entrypoint]
        required.extend(profile.get("skills", []))
        optional = []
        for stage_id in workflow["modes"][mode]["stages"]:
            stage = dict(stages_by_id[stage_id])
            if scope == "LOCAL_PACKAGE" and set(stage["effects"]) & {"remote-write", "deploy", "release"}:
                continue
            if scope == "LOCAL_PACKAGE" and stage_id == "artifact":
                continue
            stage["skills"] = [entrypoint if skill == workflow["entrypoint"] else skill
                               for skill in stage["skills"]]
            if stage_id in stage_contracts:
                stage["contract"] = stage_contracts[stage_id]
            stage["skills"] = list(dict.fromkeys(
                stage["skills"] + selected["bindings"].get(stage_id, [])))
            stage["optional_skills"] = list(dict.fromkeys(
                stage["optional_skills"] + selected["optional_bindings"].get(stage_id, [])))
            required.extend(stage["skills"])
            optional.extend(stage["optional_skills"])
            stages.append(stage)
        required = list(dict.fromkeys(required))
        optional = [name for name in dict.fromkeys(optional) if name not in required]
        candidates, actions = capabilities.bindings(
            workflow, selected, [s["id"] for s in stages], category, mode, scope)
        return {
            "kind": "offline-plan",
            "workflow": workflow["id"],
            "mode": mode,
            "delivery_mode": workflow["modes"][mode]["delivery_mode"],
            "adapter": adapter,
            "adapter_contract": selected["contract"],
            "work_category": category,
            "classification_status": "SELECTED" if category else "REQUIRED_BEFORE_EXECUTION",
            "category_contract": profile.get("contract"),
            "scope": scope,
            "scope_status": "REQUESTED_NOT_AUTHORIZATION" if scope else "REQUIRES_TARGET_CONFIRMATION",
            "asset": asset,
            "domain_stages": profile.get("assets", {}).get(asset, profile.get("domain_stages", [])),
            "impact_status": "REQUIRES_DEPENDENCY_REVIEW" if asset else "REQUIRES_IMPACT_REVIEW",
            "capabilities": candidates,
            "action_bindings": actions,
            "capability_registry": "workflows/ai-development.json#capabilities",
            "extension_skills": {n: s["path"] for n, s in workflow["skills"].items()
                                 if s["role"] == "extension"},
            "external_tools": selected["external_tools"],
            "entrypoint": workflow["skills"][entrypoint]["path"],
            "skills": required,
            "optional_skills": optional,
            "skill_paths": {name: workflow["skills"][name]["path"]
                            for name in required + optional},
            "stages": stages,
        }

    def doctor(self, mode="feature", adapter="local", category=None, scope=None, asset=None):
        return capabilities.discover(self.plan(mode, adapter, category, scope, asset))

    def evaluate(self, cases: dict) -> dict:
        """Evaluate routing expectations, not model or deployment quality."""
        try:
            registrations = self._registrations()  # One validated snapshot per suite, never across calls.
        except (OSError, ValueError) as exc:
            raise ValueError(f"注册校验失败：{exc}") from exc
        suite = self._schema(cases, "评测")
        if suite.get("kind") != "offline-routing":
            raise ValueError("评测 kind 必须是 offline-routing")
        rows = suite.get("cases")
        if not isinstance(rows, list) or not rows:
            raise ValueError("评测 cases 必须是非空列表")
        results = []
        ids = []
        for row in rows:
            row = object_value(row, "评测 case")
            if not set(row) <= {"id", "mode", "adapter", "category", "scope", "asset", "expect", "expect_error"}:
                raise ValueError("评测 case 存在未知字段")
            case_id = identifier(row.get("id"), "case.id")
            ids.append(case_id)
            mode = identifier(row.get("mode"), f"{case_id}.mode")
            adapter = identifier(row.get("adapter"), f"{case_id}.adapter")
            failures = []
            if "expect_error" in row:
                expected_error = row["expect_error"]
                if "expect" in row or not isinstance(expected_error, str) or not expected_error.strip():
                    raise ValueError(f"{case_id} 需要独立且非空的 expect_error")
                try:
                    self._plan(*registrations, mode, adapter, row.get("category"), row.get("scope"), row.get("asset"))
                except ValueError as exc:
                    if expected_error not in str(exc):
                        failures.append(f"预期错误 {expected_error!r}，实际 {str(exc)!r}")
                else:
                    failures.append("预期拒绝，但计划成功")
            else:
                expected = object_value(row.get("expect"), f"{case_id}.expect")
                allowed = {"required_stages", "forbidden_stages", "required_skills",
                           "forbidden_skills", "optional_skills", "forbidden_effects", "delivery_mode",
                           "required_domain_stages", "forbidden_domain_stages", "required_capabilities"}
                if not expected or not set(expected) <= allowed:
                    raise ValueError(f"{case_id}.expect 为空或存在未知断言")
                for key, value in expected.items():
                    if key == "delivery_mode":
                        if not isinstance(value, str) or value not in set(MODES.values()):
                            raise ValueError(f"{case_id}.delivery_mode 无效")
                    else:
                        strings(value, f"{case_id}.{key}", nonempty=True)
                        if key == "forbidden_effects" and not set(value) <= EFFECTS:
                            raise ValueError(f"{case_id}.forbidden_effects 无效")
                try:
                    plan = self._plan(*registrations, mode, adapter, row.get("category"), row.get("scope"), row.get("asset"))
                except ValueError as exc:
                    failures.append(str(exc))
                else:
                    stages = [stage["id"] for stage in plan["stages"]]
                    actual = {
                        "required_stages": stages,
                        "forbidden_stages": stages,
                        "required_skills": plan["skills"],
                        "forbidden_skills": list(plan["skill_paths"]),
                        "optional_skills": plan["optional_skills"],
                        "required_domain_stages": plan["domain_stages"],
                        "forbidden_domain_stages": plan["domain_stages"],
                        "required_capabilities": [c["id"] for c in plan["capabilities"]],
                        "forbidden_effects": {effect for stage in plan["stages"] for effect in stage["effects"]},
                    }
                    for key, value in expected.items():
                        if key == "delivery_mode":
                            if value != plan["delivery_mode"]:
                                failures.append(f"delivery_mode 预期 {value}，实际 {plan['delivery_mode']}")
                            continue
                        forbidden = key.startswith("forbidden_")
                        mismatch = set(value) & set(actual[key]) if forbidden else set(value) - set(actual[key])
                        if mismatch:
                            failures.append(f"{key} 不满足：{', '.join(sorted(mismatch))}")
                        if key == "required_stages" and not mismatch:
                            positions = [stages.index(stage) for stage in value]
                            if positions != sorted(positions):
                                failures.append("required_stages 顺序不满足")
            results.append({"id": case_id, "passed": not failures, "failures": failures})
        strings(ids, "case.id", nonempty=True)
        passed = sum(result["passed"] for result in results)
        return {"kind": "offline-routing", "total": len(results), "passed": passed,
                "failed": len(results) - passed, "results": results}
