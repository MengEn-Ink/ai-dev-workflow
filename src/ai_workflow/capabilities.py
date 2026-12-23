"""Validate classified discovery contracts without invoking platform commands."""
from __future__ import annotations

import re
import shutil

CATEGORIES = {"agentnative", "charts"}
SCOPES = {"LOCAL_PACKAGE", "NON_PRODUCTION", "MERGE", "RELEASE"}
GROUPS = ("testing", "review", "diagnostics", "platform")
ENTRYPOINT = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")


def validate(repository, workflow, strings, object_value, identifier, effects):
    categories = object_value(workflow.get("categories", {}), "categories")
    if categories and set(categories) != CATEGORIES:
        raise ValueError("categories 必须定义 agentnative/charts")
    stage_ids = {s["id"] for s in workflow["stages"]}
    for name, value in categories.items():
        category = object_value(value, f"category.{name}")
        repository._contract(category.get("contract"), f"category.{name}.contract")
        names = strings(category.get("skills"), f"category.{name}.skills")
        repository._skill_names(names, workflow["skills"], "domain", f"category.{name}")
        entrypoint = category.get("entrypoint", workflow.get("entrypoint"))
        if entrypoint not in workflow["skills"] or workflow["skills"][entrypoint]["role"] not in ("core", "domain"):
            raise ValueError(f"category.{name}.entrypoint 必须是 core 或 domain Skill")
        strings(category.get("workstreams"), f"category.{name}.workstreams", nonempty=True)
        stages = strings(category.get("domain_stages"), f"category.{name}.domain_stages", nonempty=True)
        assets = object_value(category.get("assets"), f"category.{name}.assets")
        for asset, selected in assets.items():
            identifier(asset, "asset")
            chosen = strings(selected, f"asset.{asset}", nonempty=True)
            if not set(chosen) <= set(stages) or chosen != [s for s in stages if s in chosen]:
                raise ValueError(f"asset.{asset} 领域阶段或顺序错误")
        contracts = object_value(category.get("stage_contracts", {}), f"category.{name}.stage_contracts")
        for stage, contract in contracts.items():
            if stage not in stage_ids:
                raise ValueError(f"category.{name}.stage_contracts 引用了未知阶段：{stage}")
            repository._contract(contract, f"category.{name}.stage_contracts.{stage}")
    capabilities = object_value(workflow.get("capabilities", {}), "capabilities")
    for name, value in capabilities.items():
        identifier(name, "capability.id")
        cap = object_value(value, f"capability.{name}")
        if cap.get("kind") not in ("skill", "cli", "mcp") or cap.get("group") not in GROUPS:
            raise ValueError(f"capability.{name} kind/group 无效")
        for field, valid in (("categories", set(categories)), ("stages", stage_ids)):
            selected = strings(cap.get(field), f"capability.{name}.{field}", nonempty=True)
            if not set(selected) <= valid:
                raise ValueError(f"capability.{name}.{field} 引用了未知注册")
        entries = strings(cap.get("entrypoints"), f"capability.{name}.entrypoints")
        if any(not ENTRYPOINT.fullmatch(entry) for entry in entries):
            raise ValueError(f"capability.{name} CLI 入口必须是二进制名称")
        if cap["kind"] == "cli" and not entries:
            raise ValueError(f"capability.{name} 缺 CLI 入口")
        for field in ("source", "discovery", "limitations"):
            if not isinstance(cap.get(field), str) or not cap[field].strip():
                raise ValueError(f"capability.{name}.{field} 不能为空")
    actions = object_value(workflow.get("actions", {}), "actions")
    for name, value in actions.items():
        identifier(name, "action.id")
        action = object_value(value, f"action.{name}")
        provider = identifier(action.get("provider"), f"action.{name}.provider")
        effect = identifier(action.get("effect"), f"action.{name}.effect")
        if provider not in capabilities or effect not in effects:
            raise ValueError(f"action.{name} provider/effect 无效")
        stages = strings(action.get("stages"), f"action.{name}.stages", nonempty=True)
        if not set(stages) <= set(capabilities[action["provider"]]["stages"]):
            raise ValueError(f"action.{name} 超出提供方阶段")
        for field in ("object", "operation", "authorization", "readback", "required_when"):
            if not isinstance(action.get(field), str) or not action[field].strip():
                raise ValueError(f"action.{name}.{field} 不能为空")
        strings(action.get("evidence_fields"), f"action.{name}.evidence_fields", nonempty=True)
        if action["effect"] != "read" and action["authorization"] == "READ_ONLY":
            raise ValueError(f"action.{name} 写入不能标为只读授权")


def bindings(workflow, adapter, stage_ids, category, mode, scope):
    """Return available candidates, never an instruction to execute all of them."""
    stage_ids = set(stage_ids)
    caps = workflow.get("capabilities", {})
    names = set(adapter.get("capabilities", []))
    if category:
        names.update(name for name, c in caps.items() if c["group"] != "platform")
    selected = []
    for name in caps:
        cap = caps[name]
        if (name in names and (category is None or category in cap["categories"])
                and set(cap["stages"]) & stage_ids):
            selected.append(dict(cap, id=name, required=False,
                                 availability="NOT_CHECKED", identity="UNKNOWN",
                                 permissions="UNKNOWN", target_support="UNKNOWN"))
    providers = {cap["id"] for cap in selected}
    actions = [dict(a, id=name) for name, a in workflow.get("actions", {}).items()
               if a["provider"] in providers and set(a["stages"]) & stage_ids
               and not (mode == "release" and a["effect"] == "code")
               and not (mode != "release" and a["effect"] == "release")
               and (a["effect"] == "read" or (mode != "read-only" and scope != "LOCAL_PACKAGE"))]
    return selected, actions


def discover(plan):
    """PATH lookup only; do not execute help, auth, or even version commands."""
    capabilities = []
    for cap in plan["capabilities"]:
        entries = []
        for binary in cap["entrypoints"]:
            path = shutil.which(binary)
            entries.append({"name": binary, "status": "FOUND" if path else "MISSING", "path": path})
        capabilities.append({"id": cap["id"], "kind": cap["kind"], "source": cap["source"],
                             "entrypoints": entries, "identity": "UNKNOWN",
                             "permissions": "UNKNOWN", "target_support": "UNKNOWN",
                             "source_status": "REQUIRES_SKILL_RESOLUTION"})
    return {"kind": "local-discovery", "work_category": plan["work_category"],
            "adapter": plan["adapter"], "capabilities": capabilities}
