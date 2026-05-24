"""Parsers for Gherkin feature files and Cypress step definitions."""

import re
from dataclasses import dataclass, field
from typing import Any

JIRA_ID_PATTERN = re.compile(
    r"\b(?:JIRA|jira|@jira)[-:\s]*([A-Z][A-Z0-9]+-\d+)\b|@([A-Z][A-Z0-9]+-\d+)\b",
    re.IGNORECASE,
)
CODEBEAMER_ID_PATTERN = re.compile(
    r"\b(?:CB|codebeamer|@cb)[-:\s]*(\d+)\b|@CB-(\d+)\b",
    re.IGNORECASE,
)
STEP_LINE_PATTERN = re.compile(
    r"^\s*(Given|When|Then|And|But)\s+(.+)$", re.IGNORECASE
)
CYPRESS_STEP_PATTERN = re.compile(
    r"(?:Given|When|Then|And|But)\s*\(\s*"
    r"(?:/(.+?)/|[`'\"](.+?)[`'\"])\s*,\s*(?:async\s*)?\([^)]*\)\s*=>\s*\{",
    re.DOTALL | re.IGNORECASE,
)
CY_SELECTOR_PATTERN = re.compile(
    r"cy\.(?:get|contains|xpath|find)\s*\(\s*[`'\"]([^`'\"]+)[`'\"]"
)


@dataclass
class ParsedGherkinStep:
    step: str
    keyword: str
    feature: str
    scenario: str
    tags: list[str] = field(default_factory=list)
    source: str = ""
    jira_ids: list[str] = field(default_factory=list)
    codebeamer_ids: list[str] = field(default_factory=list)
    scenario_type: str = "scenario"  # scenario | scenario_outline

    def normalized_step(self) -> str:
        """Normalize for duplicate detection (strip keyword prefix for matching)."""
        return re.sub(
            r"^(given|when|then|and|but)\s+",
            "",
            self.step.strip(),
            flags=re.IGNORECASE,
        ).lower()

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "gherkin_step",
            "step": self.step,
            "keyword": self.keyword,
            "feature": self.feature,
            "scenario": self.scenario,
            "tags": self.tags,
            "source": self.source,
            "jira_ids": self.jira_ids,
            "codebeamer_ids": self.codebeamer_ids,
            "scenario_type": self.scenario_type,
            "step_normalized": self.normalized_step(),
        }


@dataclass
class ParsedScenarioChunk:
    """Feature file chunk — one scenario or outline block."""
    feature: str
    scenario: str
    content: str
    tags: list[str]
    source: str
    jira_ids: list[str]
    codebeamer_ids: list[str]
    scenario_type: str


@dataclass
class ParsedCypressImplementation:
    step_pattern: str
    keyword: str
    implementation: str
    selectors: list[str]
    imports: list[str]
    source: str
    helper_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "cypress_step",
            "step": self.step_pattern,
            "keyword": self.keyword,
            "implementation": self.implementation,
            "selectors": self.selectors,
            "imports": self.imports,
            "source": self.source,
            "helper_name": self.helper_name,
        }


class FeatureFileParser:
    def parse(self, content: str, source: str) -> tuple[list[ParsedScenarioChunk], list[ParsedGherkinStep]]:
        lines = content.splitlines()
        feature_name = ""
        feature_tags: list[str] = []
        file_jira: list[str] = []
        file_cb: list[str] = []

        scenarios: list[ParsedScenarioChunk] = []
        steps: list[ParsedGherkinStep] = []

        current_tags: list[str] = []
        current_scenario = ""
        current_scenario_type = "scenario"
        scenario_lines: list[str] = []
        in_scenario = False

        def flush_scenario() -> None:
            nonlocal in_scenario, scenario_lines, current_scenario
            if not in_scenario or not scenario_lines:
                return
            block = "\n".join(scenario_lines)
            all_tags = list(dict.fromkeys(feature_tags + current_tags))
            jira = list(dict.fromkeys(file_jira + _extract_jira_ids(block)))
            cb = list(dict.fromkeys(file_cb + _extract_codebeamer_ids(block)))
            scenarios.append(
                ParsedScenarioChunk(
                    feature=feature_name,
                    scenario=current_scenario,
                    content=block,
                    tags=all_tags,
                    source=source,
                    jira_ids=jira,
                    codebeamer_ids=cb,
                    scenario_type=current_scenario_type,
                )
            )
            for line in scenario_lines:
                m = STEP_LINE_PATTERN.match(line)
                if m:
                    keyword, body = m.group(1), m.group(2).strip()
                    step_text = f"{keyword} {body}"
                    steps.append(
                        ParsedGherkinStep(
                            step=step_text,
                            keyword=keyword.capitalize(),
                            feature=feature_name,
                            scenario=current_scenario,
                            tags=all_tags,
                            source=source,
                            jira_ids=jira,
                            codebeamer_ids=cb,
                            scenario_type=current_scenario_type,
                        )
                    )
            scenario_lines = []
            in_scenario = False

        for raw in lines:
            line = raw.rstrip()
            stripped = line.strip()

            if stripped.startswith("@"):
                tags = [t.strip() for t in stripped.split("@") if t.strip()]
                if in_scenario and not stripped.lower().startswith("@scenario"):
                    current_tags.extend(tags)
                else:
                    if not in_scenario:
                        feature_tags.extend(tags)
                    current_tags = tags
                continue

            if stripped.lower().startswith("feature:"):
                flush_scenario()
                feature_name = stripped.split(":", 1)[1].strip()
                file_jira = _extract_jira_ids(content)
                file_cb = _extract_codebeamer_ids(content)
                continue

            if stripped.lower().startswith("scenario outline:"):
                flush_scenario()
                current_scenario_type = "scenario_outline"
                current_scenario = stripped.split(":", 1)[1].strip()
                in_scenario = True
                scenario_lines = [line]
                continue

            if stripped.lower().startswith("scenario:"):
                flush_scenario()
                current_scenario_type = "scenario"
                current_scenario = stripped.split(":", 1)[1].strip()
                in_scenario = True
                scenario_lines = [line]
                continue

            if in_scenario:
                scenario_lines.append(line)

        flush_scenario()
        return scenarios, steps


class CypressStepParser:
    def parse_file(self, content: str, source: str) -> list[ParsedCypressImplementation]:
        implementations: list[ParsedCypressImplementation] = []
        imports = _extract_imports(content)

        for match in CYPRESS_STEP_PATTERN.finditer(content):
            regex_pat = match.group(1) or ""
            string_pat = match.group(2) or ""
            pattern = regex_pat or string_pat
            start = match.start()
            body = _extract_brace_block(content, match.end() - 1)
            keyword = _keyword_from_match(match.group(0))
            selectors = CY_SELECTOR_PATTERN.findall(body)
            implementations.append(
                ParsedCypressImplementation(
                    step_pattern=pattern,
                    keyword=keyword,
                    implementation=body.strip(),
                    selectors=selectors,
                    imports=imports,
                    source=source,
                )
            )

        # Helper functions in support files
        if "support" in source.lower():
            for helper in _extract_named_functions(content):
                implementations.append(
                    ParsedCypressImplementation(
                        step_pattern=helper["name"],
                        keyword="helper",
                        implementation=helper["body"],
                        selectors=CY_SELECTOR_PATTERN.findall(helper["body"]),
                        imports=imports,
                        source=source,
                        helper_name=helper["name"],
                    )
                )

        return implementations


def _extract_jira_ids(text: str) -> list[str]:
    ids = []
    for m in JIRA_ID_PATTERN.finditer(text):
        ids.append(m.group(1) or m.group(2))
    return list(dict.fromkeys(ids))


def _extract_codebeamer_ids(text: str) -> list[str]:
    ids = []
    for m in CODEBEAMER_ID_PATTERN.finditer(text):
        val = m.group(1) or m.group(2)
        ids.append(f"CB-{val}" if not str(val).startswith("CB") else str(val))
    return list(dict.fromkeys(ids))


def _extract_imports(content: str) -> list[str]:
    return re.findall(r"^import\s+.+$", content, re.MULTILINE)


def _keyword_from_match(fragment: str) -> str:
    m = re.match(r"(Given|When|Then|And|But)", fragment, re.IGNORECASE)
    return m.group(1).capitalize() if m else "Given"


def _extract_brace_block(content: str, open_brace_idx: int) -> str:
    depth = 0
    start = open_brace_idx
    for i in range(open_brace_idx, len(content)):
        if content[i] == "{":
            depth += 1
        elif content[i] == "}":
            depth -= 1
            if depth == 0:
                return content[start : i + 1]
    return content[start : min(start + 500, len(content))]


def _extract_named_functions(content: str) -> list[dict[str, str]]:
    helpers = []
    pattern = re.compile(
        r"(?:export\s+)?function\s+(\w+)\s*\([^)]*\)\s*\{",
        re.MULTILINE,
    )
    for m in pattern.finditer(content):
        name = m.group(1)
        body = _extract_brace_block(content, m.end() - 1)
        helpers.append({"name": name, "body": body})
    return helpers
