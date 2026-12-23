.PHONY: validate test catalog catalog-check workflow workflow-check eval trae-check trae-sync cli-check snapshot profile check

MODE ?= feature
ADAPTER ?= local
CATEGORY ?=
SCOPE ?=
ASSET ?=

validate:
	python3 scripts/validate_skills.py

test:
	python3 -m unittest discover -s tests -v

catalog:
	python3 scripts/build_catalog.py

catalog-check:
	python3 scripts/check_catalog.py

workflow:
	python3 scripts/workflow.py plan --mode "$(MODE)" --adapter "$(ADAPTER)" $(if $(CATEGORY),--category "$(CATEGORY)") $(if $(SCOPE),--scope "$(SCOPE)") $(if $(ASSET),--asset "$(ASSET)")

workflow-check:
	python3 scripts/workflow.py check

eval:
	python3 scripts/workflow.py eval

trae-check:
	python3 scripts/sync_trae.py check

trae-sync:
	python3 scripts/sync_trae.py sync

cli-check:
	python3 scripts/cli_doctor.py

snapshot:
	python3 skills/dev-agentnative-delivery/scripts/repo_snapshot.py

profile:
	python3 scripts/session_profile.py

check: validate test catalog-check workflow-check eval trae-check
	python3 -m compileall -q scripts src skills
	python3 skills/dev-plan/scripts/update_favorites.py --check
	@if command -v gitleaks >/dev/null 2>&1; then gitleaks git --redact --no-banner && gitleaks dir . --redact --no-banner; else echo "WARN: 未安装 gitleaks，已跳过本地敏感信息扫描；提交前需补齐"; fi
