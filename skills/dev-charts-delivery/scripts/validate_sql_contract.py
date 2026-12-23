#!/usr/bin/env python3

import argparse
import hashlib
from datetime import datetime, timezone
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


class SQLParseError(ValueError):
    """Raised when a repository SQL construct cannot be parsed reliably."""


PACKAGE_CONTRACT_FILES = {
    "dorado-task-spec.yaml": ("tasks", "tasks"),
    "aeolus-spec.yaml": ("datasets", "datasets"),
    "field-mapping.yaml": ("fields", "field_mappings"),
    "asset-inventory.yaml": ("assets", "assets"),
}


@dataclass(frozen=True)
class _Token:
    value: str
    kind: str
    depth: int


def strip_sql_comments(sql: str) -> str:
    """Remove -- and /* */ comments while preserving string contents."""
    output: list[str] = []
    index = 0
    while index < len(sql):
        char = sql[index]
        if char in ("'", '"', "`"):
            quote = char
            output.append(char)
            index += 1
            while index < len(sql):
                char = sql[index]
                output.append(char)
                index += 1
                if char == "\\" and index < len(sql):
                    output.append(sql[index])
                    index += 1
                elif char == quote:
                    if index < len(sql) and sql[index] == quote:
                        output.append(sql[index])
                        index += 1
                    else:
                        break
            else:
                raise SQLParseError(f"unterminated {quote} quote")
            continue
        if sql.startswith("--", index):
            output.extend((" ", " "))
            index += 2
            while index < len(sql) and sql[index] != "\n":
                output.append(" ")
                index += 1
            continue
        if sql.startswith("/*", index):
            output.extend((" ", " "))
            index += 2
            while index < len(sql) and not sql.startswith("*/", index):
                output.append("\n" if sql[index] == "\n" else " ")
                index += 1
            if index >= len(sql):
                raise SQLParseError("unterminated block comment")
            output.extend((" ", " "))
            index += 2
            continue
        output.append(char)
        index += 1
    return "".join(output)


def _tokenize(sql: str) -> list[_Token]:
    sql = strip_sql_comments(sql)
    tokens: list[_Token] = []
    index = 0
    depth = 0
    while index < len(sql):
        char = sql[index]
        if char.isspace():
            index += 1
            continue
        if char == "'":
            end = index + 1
            while end < len(sql):
                if sql[end] == "\\" and end + 1 < len(sql):
                    end += 2
                    continue
                if sql[end] == "'":
                    if end + 1 < len(sql) and sql[end + 1] == "'":
                        end += 2
                        continue
                    end += 1
                    break
                end += 1
            else:
                raise SQLParseError("unterminated string literal")
            tokens.append(_Token(sql[index:end], "string", depth))
            index = end
            continue
        if char in ('"', "`"):
            quote = char
            end = index + 1
            value: list[str] = []
            while end < len(sql):
                if sql[end] == quote:
                    if end + 1 < len(sql) and sql[end + 1] == quote:
                        value.append(quote)
                        end += 2
                        continue
                    end += 1
                    break
                value.append(sql[end])
                end += 1
            else:
                raise SQLParseError(f"unterminated {quote} identifier")
            tokens.append(_Token("".join(value), "identifier", depth))
            index = end
            continue
        if sql.startswith("${", index):
            end = sql.find("}", index + 2)
            if end < 0:
                raise SQLParseError("unterminated placeholder")
            end += 1
            tokens.append(_Token(sql[index:end], "placeholder", depth))
            index = end
            continue
        if char.isalpha() or char == "_":
            end = index + 1
            while end < len(sql) and (
                sql[end].isalnum() or sql[end] in ("_", "$")
            ):
                end += 1
            tokens.append(_Token(sql[index:end], "identifier", depth))
            index = end
            continue
        if char.isdigit():
            end = index + 1
            while end < len(sql) and (sql[end].isdigit() or sql[end] == "."):
                end += 1
            tokens.append(_Token(sql[index:end], "number", depth))
            index = end
            continue
        if char == "(":
            tokens.append(_Token(char, "symbol", depth))
            depth += 1
            index += 1
            continue
        if char == ")":
            if depth == 0:
                raise SQLParseError("unmatched closing parenthesis")
            depth -= 1
            tokens.append(_Token(char, "symbol", depth))
            index += 1
            continue
        if sql[index : index + 2] in (
            "<=",
            ">=",
            "<>",
            "!=",
            "==",
            "||",
            "&&",
            "::",
        ):
            tokens.append(_Token(sql[index : index + 2], "symbol", depth))
            index += 2
            continue
        tokens.append(_Token(char, "symbol", depth))
        index += 1
    if depth:
        raise SQLParseError("unclosed parenthesis")
    return tokens


def _is_keyword(token: _Token, keyword: str) -> bool:
    return token.kind == "identifier" and token.value.upper() == keyword


def _identifier(token: _Token) -> str:
    if token.kind not in ("identifier", "placeholder"):
        raise SQLParseError(f"expected identifier, found {token.value!r}")
    return token.value.lower()


def _matching_parenthesis(tokens: list[_Token], open_index: int) -> int:
    if tokens[open_index].value != "(":
        raise SQLParseError("expected opening parenthesis")
    depth = tokens[open_index].depth
    for index in range(open_index + 1, len(tokens)):
        if tokens[index].value == ")" and tokens[index].depth == depth:
            return index
    raise SQLParseError("unclosed parenthesis")


def _parse_qualified_name(
    tokens: list[_Token], start: int
) -> tuple[str, int]:
    if start >= len(tokens):
        raise SQLParseError("expected qualified name, found end of SQL")
    parts = [_identifier(tokens[start])]
    index = start + 1
    while index < len(tokens) and tokens[index].value == ".":
        if index + 1 >= len(tokens):
            raise SQLParseError("qualified name ends with a dot")
        parts.append(_identifier(tokens[index + 1]))
        index += 2
    return ".".join(parts), index


def _split_top_level(
    tokens: list[_Token], base_depth: int
) -> list[list[_Token]]:
    parts: list[list[_Token]] = []
    current: list[_Token] = []
    angle_depth = 0
    for token in tokens:
        if token.depth == base_depth:
            if token.value == "<":
                angle_depth += 1
            elif token.value == ">" and angle_depth:
                angle_depth -= 1
            if token.value == "," and angle_depth == 0:
                if not current:
                    raise SQLParseError("empty comma-separated SQL element")
                parts.append(current)
                current = []
                continue
        current.append(token)
    if angle_depth:
        raise SQLParseError("unclosed angle bracket")
    if current:
        parts.append(current)
    return parts


def _column_names(tokens: list[_Token], open_index: int) -> list[str]:
    close_index = _matching_parenthesis(tokens, open_index)
    base_depth = tokens[open_index].depth + 1
    parts = _split_top_level(tokens[open_index + 1 : close_index], base_depth)
    columns: list[str] = []
    for part in parts:
        if not part:
            continue
        name = _identifier(part[0])
        if name.upper() in ("CONSTRAINT", "PRIMARY", "UNIQUE", "CHECK"):
            raise SQLParseError("table constraints are not supported")
        columns.append(name)
    if not columns:
        raise SQLParseError("CREATE TABLE has no columns")
    return columns


def _create_table_details(sql: str) -> tuple[str, list[str], list[str]]:
    tokens = _tokenize(sql)
    candidates: list[int] = []
    for index, token in enumerate(tokens):
        if token.depth != 0 or not _is_keyword(token, "CREATE"):
            continue
        next_index = index + 1
        if next_index < len(tokens) and _is_keyword(
            tokens[next_index], "EXTERNAL"
        ):
            next_index += 1
        if next_index < len(tokens) and _is_keyword(
            tokens[next_index], "TABLE"
        ):
            candidates.append(next_index)
    if len(candidates) != 1:
        raise SQLParseError(
            f"expected one CREATE TABLE statement, found {len(candidates)}"
        )
    index = candidates[0] + 1
    if (
        index + 2 < len(tokens)
        and _is_keyword(tokens[index], "IF")
        and _is_keyword(tokens[index + 1], "NOT")
        and _is_keyword(tokens[index + 2], "EXISTS")
    ):
        index += 3
    table_name, index = _parse_qualified_name(tokens, index)
    if index >= len(tokens) or tokens[index].value != "(":
        raise SQLParseError("CREATE TABLE column list is missing")
    columns = _column_names(tokens, index)
    close_index = _matching_parenthesis(tokens, index)
    partition_columns: list[str] = []
    search = close_index + 1
    while search < len(tokens):
        if (
            tokens[search].depth == 0
            and _is_keyword(tokens[search], "PARTITIONED")
        ):
            if (
                search + 2 >= len(tokens)
                or not _is_keyword(tokens[search + 1], "BY")
                or tokens[search + 2].value != "("
            ):
                raise SQLParseError("malformed PARTITIONED BY clause")
            partition_columns = _column_names(tokens, search + 2)
            break
        search += 1
    return table_name, columns, partition_columns


def ddl_columns(sql: str) -> list[str]:
    """Extract CREATE TABLE data columns, excluding partition columns."""
    return _create_table_details(sql)[1]


def _find_final_insert(tokens: list[_Token]) -> int:
    inserts = [
        index
        for index, token in enumerate(tokens)
        if token.depth == 0 and _is_keyword(token, "INSERT")
    ]
    if not inserts:
        raise SQLParseError("top-level INSERT statement is missing")
    return inserts[-1]


def _find_insert_select(tokens: list[_Token], insert_index: int) -> int:
    depth = tokens[insert_index].depth
    for index in range(insert_index + 1, len(tokens)):
        if tokens[index].depth == depth and _is_keyword(
            tokens[index], "SELECT"
        ):
            return index
    raise SQLParseError("top-level SELECT after INSERT is missing")


def _projection_tokens(
    tokens: list[_Token], select_index: int
) -> list[_Token]:
    depth = tokens[select_index].depth
    for index in range(select_index + 1, len(tokens)):
        token = tokens[index]
        if token.depth < depth:
            break
        if token.depth == depth and _is_keyword(token, "FROM"):
            return tokens[select_index + 1 : index]
        if token.depth == depth and token.value == ";":
            break
    raise SQLParseError("top-level SELECT FROM clause is missing")


def _is_simple_column(tokens: list[_Token]) -> bool:
    if not tokens or tokens[0].kind not in ("identifier", "placeholder"):
        return False
    index = 1
    while index < len(tokens):
        if (
            index + 1 >= len(tokens)
            or tokens[index].value != "."
            or tokens[index + 1].kind not in ("identifier", "placeholder")
        ):
            return False
        index += 2
    return True


def _is_wildcard(tokens: list[_Token]) -> bool:
    if tokens and _is_keyword(tokens[0], "DISTINCT"):
        tokens = tokens[1:]
    if len(tokens) == 1:
        return tokens[0].value == "*"
    return (
        len(tokens) >= 3
        and tokens[-1].value == "*"
        and tokens[-2].value == "."
        and _is_simple_column(tokens[:-2])
    )


def _projection_name(tokens: list[_Token], base_depth: int) -> str:
    if not tokens:
        raise SQLParseError("empty SELECT projection")
    if _is_keyword(tokens[0], "DISTINCT"):
        tokens = tokens[1:]
    if not tokens:
        raise SQLParseError("DISTINCT projection is empty")
    if _is_wildcard(tokens):
        return "*"
    top_level_as = [
        index
        for index, token in enumerate(tokens)
        if token.depth == base_depth and _is_keyword(token, "AS")
    ]
    if top_level_as:
        alias_index = top_level_as[-1] + 1
        if alias_index != len(tokens) - 1:
            raise SQLParseError("explicit SELECT alias is malformed")
        return _identifier(tokens[alias_index])
    if _is_simple_column(tokens):
        return _identifier(tokens[-1])
    operator_values = {
        "+",
        "-",
        "*",
        "/",
        "%",
        "=",
        "<",
        ">",
        "<=",
        ">=",
        "<>",
        "!=",
        "||",
        "&&",
    }
    if (
        len(tokens) > 1
        and tokens[-1].kind == "identifier"
        and tokens[-2].value not in operator_values | {"."}
    ):
        return _identifier(tokens[-1])
    raise SQLParseError(
        "SELECT expression requires an explicit output alias"
    )


def insert_projection(sql: str) -> list[str]:
    """Extract top-level projection names for the final INSERT SELECT."""
    tokens = _tokenize(sql)
    insert_index = _find_final_insert(tokens)
    select_index = _find_insert_select(tokens, insert_index)
    projection = _projection_tokens(tokens, select_index)
    parts = _split_top_level(projection, tokens[select_index].depth)
    return [
        _projection_name(part, tokens[select_index].depth) for part in parts
    ]


def _collect_cte_names(tokens: list[_Token]) -> set[str]:
    names: set[str] = set()
    for with_index, with_token in enumerate(tokens):
        if not _is_keyword(with_token, "WITH"):
            continue
        depth = with_token.depth
        index = with_index + 1
        if index < len(tokens) and _is_keyword(tokens[index], "RECURSIVE"):
            index += 1
        found = False
        while index < len(tokens):
            if (
                tokens[index].depth != depth
                or tokens[index].kind != "identifier"
            ):
                break
            name = _identifier(tokens[index])
            index += 1
            if index < len(tokens) and tokens[index].value == "(":
                index = _matching_parenthesis(tokens, index) + 1
            if (
                index >= len(tokens)
                or tokens[index].depth != depth
                or not _is_keyword(tokens[index], "AS")
            ):
                if not found:
                    raise SQLParseError("malformed CTE definition")
                break
            index += 1
            if (
                index >= len(tokens)
                or tokens[index].depth != depth
                or tokens[index].value != "("
            ):
                raise SQLParseError("CTE body must be parenthesized")
            names.add(name)
            found = True
            index = _matching_parenthesis(tokens, index) + 1
            if (
                index < len(tokens)
                and tokens[index].depth == depth
                and tokens[index].value == ","
            ):
                index += 1
                continue
            break
    return names


def source_tables(sql: str) -> list[str]:
    """Extract FROM/JOIN table names, excluding CTE names."""
    tokens = _tokenize(sql)
    cte_names = _collect_cte_names(tokens)
    sources: list[str] = []
    for index, token in enumerate(tokens):
        if not (
            _is_keyword(token, "FROM") or _is_keyword(token, "JOIN")
        ):
            continue
        source_index = index + 1
        if source_index >= len(tokens):
            raise SQLParseError(f"{token.value.upper()} source is missing")
        if tokens[source_index].value == "(":
            continue
        table_name, end_index = _parse_qualified_name(tokens, source_index)
        if (
            end_index < len(tokens)
            and tokens[end_index].value == "("
            and tokens[end_index].depth == token.depth
        ):
            raise SQLParseError(
                f"table-valued source is unsupported: {table_name}"
            )
        if table_name not in cte_names and table_name not in sources:
            sources.append(table_name)
    return sources


def _insert_details(sql: str) -> tuple[str, dict[str, str]]:
    tokens = _tokenize(sql)
    insert_index = _find_final_insert(tokens)
    index = insert_index + 1
    if index >= len(tokens) or not _is_keyword(tokens[index], "OVERWRITE"):
        raise SQLParseError("INSERT must use INSERT OVERWRITE")
    index += 1
    if index < len(tokens) and _is_keyword(tokens[index], "TABLE"):
        index += 1
    target_table, index = _parse_qualified_name(tokens, index)
    select_index = _find_insert_select(tokens, insert_index)
    assignments: dict[str, str] = {}
    while index < select_index:
        if (
            tokens[index].depth == 0
            and _is_keyword(tokens[index], "PARTITION")
        ):
            if (
                index + 1 >= select_index
                or tokens[index + 1].value != "("
            ):
                raise SQLParseError("malformed INSERT PARTITION clause")
            close_index = _matching_parenthesis(tokens, index + 1)
            parts = _split_top_level(
                tokens[index + 2 : close_index],
                tokens[index + 1].depth + 1,
            )
            for part in parts:
                if (
                    len(part) != 3
                    or part[1].value != "="
                    or part[0].kind != "identifier"
                    or part[2].kind not in ("string", "placeholder")
                ):
                    raise SQLParseError(
                        "INSERT partition must use static field = value"
                    )
                value = part[2].value
                if part[2].kind == "string":
                    value = value[1:-1].replace("''", "'")
                assignments[_identifier(part[0])] = value
            break
        index += 1
    return target_table, assignments


def _all_select_projections(tokens: list[_Token]) -> list[list[_Token]]:
    projections: list[list[_Token]] = []
    for index, token in enumerate(tokens):
        if not _is_keyword(token, "SELECT"):
            continue
        try:
            projection = _projection_tokens(tokens, index)
        except SQLParseError:
            continue
        projections.extend(_split_top_level(projection, token.depth))
    return projections


def _has_select_star(sql: str) -> bool:
    tokens = _tokenize(sql)
    return any(_is_wildcard(part) for part in _all_select_projections(tokens))


def _has_cross_join(sql: str) -> bool:
    tokens = _tokenize(sql)
    return any(
        _is_keyword(tokens[index], "CROSS")
        and _is_keyword(tokens[index + 1], "JOIN")
        and tokens[index].depth == tokens[index + 1].depth
        for index in range(len(tokens) - 1)
    )


def _has_on_one_equals_one(sql: str) -> bool:
    tokens = _tokenize(sql)
    for index, token in enumerate(tokens):
        if not _is_keyword(token, "ON"):
            continue
        values: list[_Token] = []
        for candidate in tokens[index + 1 :]:
            if candidate.depth < token.depth:
                break
            if candidate.value in ("(", ")"):
                continue
            values.append(candidate)
            if len(values) == 3:
                break
        if (
            len(values) == 3
            and values[0].kind == "number"
            and values[0].value == "1"
            and values[1].value in ("=", "==")
            and values[2].kind == "number"
            and values[2].value == "1"
        ):
            return True
    return False


def _has_utc_session_timezone(sql: str) -> bool:
    tokens = _tokenize(sql)
    expected = (
        "SET",
        "SPARK",
        ".",
        "SQL",
        ".",
        "SESSION",
        ".",
        "TIMEZONE",
        "=",
        "UTC",
        ";",
    )
    identifier_indexes = {0, 1, 3, 5, 7, 9}
    for start in range(len(tokens) - len(expected) + 1):
        segment = tokens[start : start + len(expected)]
        if any(token.depth != 0 for token in segment):
            continue
        if all(
            (
                _is_keyword(token, value)
                if index in identifier_indexes
                else token.value == value
            )
            for index, (token, value) in enumerate(zip(segment, expected))
        ):
            return True
    return False


def _is_date_value(token: _Token) -> bool:
    if token.kind == "placeholder":
        return token.value == "${date}"
    return token.kind == "string" and token.value[1:-1] == "${date}"


def _strip_predicate_parentheses(tokens: list[_Token]) -> list[_Token]:
    while (
        len(tokens) >= 2
        and tokens[0].value == "("
        and _matching_parenthesis(tokens, 0) == len(tokens) - 1
    ):
        tokens = tokens[1:-1]
    return tokens


def _split_boolean(
    tokens: list[_Token], keyword: str
) -> list[list[_Token]]:
    if not tokens:
        return [[]]
    base_depth = min(token.depth for token in tokens)
    parts: list[list[_Token]] = []
    current: list[_Token] = []
    for token in tokens:
        if token.depth == base_depth and _is_keyword(token, keyword):
            parts.append(current)
            current = []
        else:
            current.append(token)
    parts.append(current)
    return parts


def _is_date_equality(
    tokens: list[_Token],
    qualifiers: Optional[set[str]] = None,
) -> bool:
    tokens = _strip_predicate_parentheses(tokens)
    if (
        len(tokens) < 3
        or tokens[-2].value != "="
        or not _is_date_value(tokens[-1])
    ):
        return False
    field = tokens[:-2]
    if not _is_simple_column(field) or field[-1].value.lower() != "dt":
        return False
    parts = [
        token.value.lower()
        for token in field
        if token.value != "."
    ]
    if qualifiers and len(parts) > 1:
        qualifier = ".".join(parts[:-1])
        if qualifier not in qualifiers and parts[-2] not in qualifiers:
            return False
    return True


def _predicate_requires_date(
    tokens: list[_Token],
    qualifiers: Optional[set[str]] = None,
) -> bool:
    tokens = _strip_predicate_parentheses(tokens)
    if not tokens:
        return False
    or_parts = _split_boolean(tokens, "OR")
    if len(or_parts) > 1:
        return all(
            part and _predicate_requires_date(part, qualifiers)
            for part in or_parts
        )
    and_parts = _split_boolean(tokens, "AND")
    if len(and_parts) > 1:
        return any(
            _predicate_requires_date(part, qualifiers)
            for part in and_parts
        )
    return _is_date_equality(tokens, qualifiers)


def _contains_date_equality(tokens: list[_Token]) -> bool:
    return any(
        token.kind == "identifier"
        and token.value.lower() == "dt"
        and index + 2 < len(tokens)
        and tokens[index + 1].value == "="
        and _is_date_value(tokens[index + 2])
        for index, token in enumerate(tokens)
    )


def _trim_predicate(tokens: list[_Token]) -> list[_Token]:
    if tokens and tokens[-1].value == ";":
        return tokens[:-1]
    return tokens


def _is_expected_partition_filter(partition_filter: object) -> bool:
    if not isinstance(partition_filter, str):
        return False
    try:
        tokens = _trim_predicate(_tokenize(partition_filter))
    except SQLParseError:
        return False
    return _predicate_requires_date(tokens)


def _has_date_where_filter(sql: str) -> bool:
    tokens = _tokenize(sql)
    boundaries = {
        "GROUP",
        "ORDER",
        "LIMIT",
        "DISTRIBUTE",
        "SORT",
        "CLUSTER",
        "UNION",
        "HAVING",
        "QUALIFY",
        "WINDOW",
    }
    found_date_filter = False
    for where_index, where_token in enumerate(tokens):
        if not _is_keyword(where_token, "WHERE"):
            continue
        end = len(tokens)
        for index in range(where_index + 1, len(tokens)):
            token = tokens[index]
            if token.depth < where_token.depth:
                end = index
                break
            if (
                token.depth == where_token.depth
                and token.kind == "identifier"
                and token.value.upper() in boundaries
            ):
                end = index
                break
        predicate = _trim_predicate(tokens[where_index + 1 : end])
        if not _contains_date_equality(predicate):
            continue
        found_date_filter = True
        if not _predicate_requires_date(predicate):
            return False
    return found_date_filter


def _query_requires_date_filter(
    tokens: list[_Token],
    select_index: int,
    qualifiers: set[str],
) -> bool:
    depth = tokens[select_index].depth
    where_index: Optional[int] = None
    end = len(tokens)
    boundaries = {
        "GROUP",
        "ORDER",
        "LIMIT",
        "DISTRIBUTE",
        "SORT",
        "CLUSTER",
        "UNION",
        "HAVING",
        "QUALIFY",
        "WINDOW",
    }
    for index in range(select_index + 1, len(tokens)):
        token = tokens[index]
        if token.depth < depth:
            end = index
            break
        if token.depth != depth:
            continue
        if _is_keyword(token, "WHERE") and where_index is None:
            where_index = index
            continue
        if (
            token.kind == "identifier"
            and token.value.upper() in boundaries
        ):
            end = index
            break
        if token.value == ";":
            end = index
            break
    if where_index is None:
        return False
    predicate = _trim_predicate(tokens[where_index + 1 : end])
    return (
        _contains_date_equality(predicate)
        and _predicate_requires_date(predicate, qualifiers)
    )


def _unbounded_source_branches(
    sql: str, source_table: str
) -> int:
    tokens = _tokenize(sql)
    target = source_table.lower()
    unbounded = 0
    matches = 0
    reserved_alias_keywords = {
        "WHERE",
        "JOIN",
        "LEFT",
        "RIGHT",
        "FULL",
        "INNER",
        "CROSS",
        "ON",
        "GROUP",
        "ORDER",
        "UNION",
        "LIMIT",
        "HAVING",
    }
    for index, token in enumerate(tokens):
        if not (
            _is_keyword(token, "FROM") or _is_keyword(token, "JOIN")
        ):
            continue
        source_index = index + 1
        if (
            source_index >= len(tokens)
            or tokens[source_index].value == "("
        ):
            continue
        table_name, table_end = _parse_qualified_name(tokens, source_index)
        if table_name != target:
            continue
        matches += 1
        qualifiers = {target, target.rsplit(".", 1)[-1]}
        if (
            table_end < len(tokens)
            and tokens[table_end].kind == "identifier"
            and tokens[table_end].depth == token.depth
            and tokens[table_end].value.upper()
            not in reserved_alias_keywords
        ):
            qualifiers.add(tokens[table_end].value.lower())
        select_index: Optional[int] = None
        for candidate_index in range(index - 1, -1, -1):
            candidate = tokens[candidate_index]
            if candidate.depth < token.depth:
                break
            if (
                candidate.depth == token.depth
                and _is_keyword(candidate, "SELECT")
            ):
                select_index = candidate_index
                break
            if (
                candidate.depth == token.depth
                and _is_keyword(candidate, "UNION")
            ):
                break
        if (
            select_index is None
            or not _query_requires_date_filter(
                tokens, select_index, qualifiers
            )
        ):
            unbounded += 1
    return -1 if matches == 0 else unbounded


def _read_repo_sql(
    repo_root: Path,
    path_value: object,
    field_name: str,
    errors: list[str],
) -> Optional[tuple[str, str]]:
    if not isinstance(path_value, str) or not path_value:
        errors.append(f"missing {field_name}")
        return None
    repo_root = repo_root.resolve()
    path = (repo_root / path_value).resolve()
    try:
        path.relative_to(repo_root)
    except ValueError:
        errors.append(f"{field_name} escapes repo root: {path_value}")
        return None
    if not path.is_file():
        errors.append(f"{field_name} does not exist: {path_value}")
        return None
    try:
        return path_value, path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        errors.append(f"cannot read {field_name}: {path_value}: {error}")
        return None


def _common_sql_errors(sql: str, path: str) -> list[str]:
    errors: list[str] = []
    if _has_select_star(sql):
        errors.append(f"production SELECT * is forbidden: {path}")
    if _has_cross_join(sql):
        errors.append(f"unconditional CROSS JOIN is forbidden: {path}")
    if _has_on_one_equals_one(sql):
        errors.append(f"ON 1=1 is forbidden: {path}")
    return errors


def _requires_task_metadata(task: dict) -> bool:
    action = task.get("action")
    platform_identifier = task.get("platform_identifier")
    return (
        isinstance(action, str) and action.upper() == "UPDATE"
    ) or platform_identifier not in (None, "")


def _task_metadata_errors(tasks: list, repo_root: Path) -> list[str]:
    required_tasks = [
        (index, task)
        for index, task in enumerate(tasks)
        if isinstance(task, dict) and _requires_task_metadata(task)
    ]
    if not required_tasks:
        return []
    errors: list[str] = []
    metadata_path = repo_root / "dorado" / "tasks_metadata.json"
    metadata_tasks: list = []
    if not metadata_path.resolve().is_relative_to(repo_root.resolve()):
        return ["Dorado metadata path escapes repo root"]
    if not metadata_path.is_file():
        errors.append(
            "Dorado metadata file does not exist: "
            "dorado/tasks_metadata.json"
        )
    else:
        try:
            document = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            errors.append(f"invalid Dorado metadata: {error}")
        else:
            if (
                not isinstance(document, dict)
                or not isinstance(document.get("tasks"), list)
            ):
                errors.append(
                    "invalid Dorado metadata: expected object with tasks list"
                )
            else:
                metadata_tasks = document["tasks"]
    for task_index, task in required_tasks:
        platform_identifier = task.get("platform_identifier")
        if platform_identifier in (None, ""):
            errors.append(
                "task platform_identifier is required for metadata lookup: "
                f"task[{task_index}]"
            )
            continue
        matches = [
            item
            for item in metadata_tasks
            if isinstance(item, dict)
            and item.get("taskId") is not None
            and str(item["taskId"]) == str(platform_identifier)
        ]
        if len(matches) != 1:
            errors.append(
                "taskId must match exactly one metadata task: "
                f"{platform_identifier}: found {len(matches)}"
            )
            continue
        expected_path = task.get("repo_path")
        actual_path = matches[0].get("repoPath")
        if (
            not isinstance(expected_path, str)
            or not isinstance(actual_path, str)
            or Path(actual_path).as_posix()
            != Path(expected_path).as_posix()
        ):
            errors.append(
                "Dorado metadata repoPath mismatch: "
                f"taskId {platform_identifier}: "
                f"{actual_path!r} != {expected_path!r}"
            )
    return errors


def _field_mapping_errors(
    task: dict,
    target_table: str,
    ddl_column_names: list[str],
    field_mappings: list,
) -> list[str]:
    target_asset_id = task.get("target_asset_id")
    if not isinstance(target_asset_id, str) or not target_asset_id:
        return [f"missing target_asset_id for field_mappings: {target_table}"]
    selected = [
        mapping
        for mapping in field_mappings
        if isinstance(mapping, dict)
        and mapping.get("target_asset_id") == target_asset_id
        and mapping.get("partition") is not True
    ]
    errors: list[str] = []
    ordered_fields: list[tuple[int, str]] = []
    ordinals: set[int] = set()
    for mapping in selected:
        ordinal = mapping.get("ordinal")
        target_field = mapping.get("target_field")
        if not isinstance(ordinal, int) or isinstance(ordinal, bool):
            errors.append(
                f"invalid field_mapping ordinal: {target_table}: "
                f"{ordinal!r}"
            )
            continue
        if ordinal in ordinals:
            errors.append(
                f"duplicate field_mapping ordinal: {target_table}: {ordinal}"
            )
            continue
        ordinals.add(ordinal)
        if not isinstance(target_field, str) or not target_field:
            errors.append(
                f"invalid field_mapping target_field: {target_table}: "
                f"{target_field!r}"
            )
            continue
        ordered_fields.append((ordinal, target_field.lower()))
    mapping_columns = [
        field for _, field in sorted(ordered_fields, key=lambda item: item[0])
    ]
    if mapping_columns != ddl_column_names:
        errors.append(
            "field_mappings/DDL column order mismatch: "
            f"{target_table}: mappings={mapping_columns}, "
            f"DDL={ddl_column_names}"
        )
    return errors


def _asset_errors(assets: list, repo_root: Path) -> list[str]:
    errors: list[str] = []
    resolved_root = repo_root.resolve()
    for index, asset in enumerate(assets):
        if not isinstance(asset, dict):
            errors.append(f"invalid asset at index {index}: expected object")
            continue
        asset_id = asset.get("id", f"asset[{index}]")
        repo_path = asset.get("repo_path")
        expected_hash = asset.get("content_sha256")
        if repo_path in (None, ""):
            if expected_hash not in (None, ""):
                errors.append(f"missing asset repo_path: {asset_id}")
            continue
        if not isinstance(repo_path, str):
            errors.append(f"invalid asset repo_path: {asset_id}")
            continue
        if not isinstance(expected_hash, str) or not expected_hash:
            errors.append(f"missing asset content_sha256: {asset_id}")
            continue
        path = (resolved_root / repo_path).resolve()
        try:
            path.relative_to(resolved_root)
        except ValueError:
            errors.append(
                f"asset repo_path escapes repo root: {asset_id}: {repo_path}"
            )
            continue
        if not path.is_file():
            errors.append(
                f"asset repo_path does not exist: {asset_id}: {repo_path}"
            )
            continue
        try:
            actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as error:
            errors.append(
                f"cannot read asset repo_path: {asset_id}: "
                f"{repo_path}: {error}"
            )
            continue
        if actual_hash != expected_hash.lower():
            errors.append(
                f"asset content_sha256 mismatch: {asset_id}: {repo_path}"
            )
    return errors


def validate_sql_contract(contract: dict, repo_root: Path) -> list[str]:
    """Check the DDL, Writer, and task mappings registered by the contract."""
    errors: list[str] = []
    tasks = contract.get("tasks", [])
    datasets = contract.get("datasets", [])
    has_field_mappings = "field_mappings" in contract
    field_mappings = contract.get("field_mappings", [])
    has_assets = "assets" in contract
    assets = contract.get("assets", [])
    if not isinstance(tasks, list):
        errors.append("invalid tasks contract: expected list")
        tasks = []
    if not isinstance(datasets, list):
        errors.append("invalid datasets contract: expected list")
        datasets = []
    if has_field_mappings and not isinstance(field_mappings, list):
        errors.append("invalid field_mappings contract: expected list")
        field_mappings = []
        has_field_mappings = False
    if has_assets and not isinstance(assets, list):
        errors.append("invalid assets contract: expected list")
        assets = []
        has_assets = False
    if has_assets:
        errors.extend(_asset_errors(assets, repo_root))

    repo_paths: dict[str, int] = {}
    target_paths: dict[str, set[str]] = {}
    for task in tasks:
        if not isinstance(task, dict):
            continue
        repo_path = task.get("repo_path")
        if isinstance(repo_path, str) and repo_path:
            normalized_path = Path(repo_path).as_posix()
            repo_paths[normalized_path] = repo_paths.get(normalized_path, 0) + 1
            target = task.get("target_table")
            if isinstance(target, str) and target:
                target_paths.setdefault(target.lower(), set()).add(
                    normalized_path
                )
    errors.extend(
        f"repo_path maps to multiple tasks: {path}"
        for path, count in repo_paths.items()
        if count > 1
    )
    errors.extend(
        f"target_table maps to multiple repo_paths: {target}"
        for target, paths in target_paths.items()
        if len(paths) > 1
    )
    errors.extend(_task_metadata_errors(tasks, repo_root))

    for task_index, task in enumerate(tasks):
        if not isinstance(task, dict):
            errors.append(f"invalid task at index {task_index}: expected object")
            continue
        target_value = task.get("target_table")
        target_table = (
            target_value.lower()
            if isinstance(target_value, str) and target_value
            else f"task[{task_index}]"
        )
        ddl_file = _read_repo_sql(
            repo_root, task.get("ddl_path"), "ddl_path", errors
        )
        writer_file = _read_repo_sql(
            repo_root, task.get("repo_path"), "repo_path", errors
        )
        if writer_file is not None:
            writer_path, writer_sql = writer_file
            try:
                errors.extend(_common_sql_errors(writer_sql, writer_path))
                if not _has_utc_session_timezone(writer_sql):
                    errors.append(
                        "Dorado Writer must set "
                        "spark.sql.session.timeZone=UTC: "
                        f"{writer_path}"
                    )
                sources = source_tables(writer_sql)
            except SQLParseError as error:
                errors.append(f"SQL parse error in {writer_path}: {error}")
                sources = []
            layer = str(task.get("target_layer", "")).upper()
            if layer in {"DWS", "BI", "ADS"}:
                errors.extend(
                    f"layer violation: {layer} reads {source}: {writer_path}"
                    for source in sources
                    if source.startswith("origin_log.")
                )
        if ddl_file is None or writer_file is None:
            continue
        ddl_path, ddl_sql = ddl_file
        writer_path, writer_sql = writer_file
        try:
            ddl_table, columns, partition_columns = _create_table_details(
                ddl_sql
            )
        except SQLParseError as error:
            errors.append(f"SQL parse error in {ddl_path}: {error}")
            continue
        try:
            insert_table, partition_assignments = _insert_details(writer_sql)
            projection = insert_projection(writer_sql)
        except SQLParseError as error:
            errors.append(f"SQL parse error in {writer_path}: {error}")
            continue
        if has_field_mappings:
            errors.extend(
                _field_mapping_errors(
                    task, target_table, columns, field_mappings
                )
            )
        if columns != projection:
            errors.append(
                "DDL/INSERT column order mismatch: "
                f"{target_table}: DDL={columns}, INSERT={projection}"
            )
        if isinstance(target_value, str) and target_value:
            if ddl_table != target_table:
                errors.append(
                    f"DDL target_table mismatch: {ddl_path}: "
                    f"{ddl_table} != {target_table}"
                )
            if insert_table != target_table:
                errors.append(
                    f"INSERT target_table mismatch: {writer_path}: "
                    f"{insert_table} != {target_table}"
                )
        if partition_columns:
            partition = task.get("partition")
            if not isinstance(partition, dict):
                errors.append(f"missing partition contract: {target_table}")
                partition = {}
            field = partition.get("field")
            expression = partition.get("expression")
            if (
                not isinstance(field, str)
                or field.lower() not in partition_columns
            ):
                errors.append(
                    f"partition field mismatch: {target_table}: "
                    f"{field!r} not in {partition_columns}"
                )
            if expression != "${date}":
                errors.append(
                    f"partition expression must be ${{date}}: {target_table}"
                )
            for partition_column in partition_columns:
                if (
                    partition_assignments.get(partition_column)
                    != "${date}"
                ):
                    errors.append(
                        f"missing ${{date}} partition: {writer_path}: "
                        f"{partition_column}"
                    )

    for dataset_index, dataset in enumerate(datasets):
        if not isinstance(dataset, dict):
            errors.append(
                f"invalid dataset at index {dataset_index}: expected object"
            )
            continue
        dataset_id = dataset.get("id", f"dataset[{dataset_index}]")
        reuse = dataset.get("sql_validation")
        if reuse is not None:
            records = contract.get("platform_evidence", [])
            invalidated = contract.get("invalidated_evidence_ids", [])
            matches = [e for e in records if isinstance(e, dict) and isinstance(reuse, dict)
                       and e.get("id") == reuse.get("evidence_id")] if isinstance(records, list) else []
            record = matches[0] if len(matches) == 1 else None
            valid = (isinstance(reuse, dict) and dataset.get("action") == "REUSE"
                     and reuse.get("status") == "REUSED"
                     and isinstance(reuse.get("evidence_id"), str) and bool(reuse["evidence_id"].strip())
                     and isinstance(reuse.get("reason"), str) and bool(reuse["reason"].strip())
                     and isinstance(reuse.get("source_config_hash"), str)
                     and len(reuse["source_config_hash"]) == 64
                     and all(c in "0123456789abcdef" for c in reuse["source_config_hash"])
                     and isinstance(record, dict) and record.get("status") in ("VERIFIED", "PASS")
                     and record.get("kind") == "DATASET_CONFIG_SNAPSHOT"
                     and isinstance(dataset.get("id"), str) and bool(dataset["id"].strip())
                     and record.get("dataset_id") == dataset["id"]
                     and isinstance(dataset.get("platform_identifier"), str) and bool(dataset["platform_identifier"].strip())
                     and record.get("platform_identifier") == dataset["platform_identifier"]
                     and isinstance(dataset.get("config_version"), str) and bool(dataset["config_version"].strip())
                     and record.get("config_version") == dataset["config_version"] == reuse.get("config_version")
                     and record.get("content_sha256") == reuse["source_config_hash"]
                     and isinstance(record.get("captured_at"), str) and bool(record["captured_at"])
                     and isinstance(invalidated, list) and record.get("id") not in invalidated)
            if valid:
                try:
                    captured = datetime.fromisoformat(record["captured_at"].replace("Z", "+00:00"))
                    valid = captured.tzinfo is not None and captured <= datetime.now(timezone.utc)
                    expires = record.get("expires_at")
                    if expires is not None:
                        valid = valid and isinstance(expires, str) and datetime.fromisoformat(
                            expires.replace("Z", "+00:00")) > datetime.now(timezone.utc)
                except (TypeError, ValueError):
                    valid = False
            if not valid:
                errors.append(f"invalid SQL reuse evidence: {dataset_id}")
            continue
        if not _is_expected_partition_filter(dataset.get("partition_filter")):
            errors.append(
                "Aeolus partition_filter must be dt = '${date}': "
                f"{dataset_id}"
            )
        extract_file = _read_repo_sql(
            repo_root,
            dataset.get("extract_sql_path"),
            "extract_sql_path",
            errors,
        )
        if extract_file is None:
            continue
        extract_path, extract_sql = extract_file
        try:
            errors.extend(_common_sql_errors(extract_sql, extract_path))
            if not _has_date_where_filter(extract_sql):
                errors.append(
                    "Aeolus extract SQL missing dt = '${date}': "
                    f"{extract_path}"
                )
            source_table = dataset.get("source_table")
            if not isinstance(source_table, str) or not source_table:
                errors.append(f"missing Aeolus source_table: {dataset_id}")
            else:
                unbounded_branches = _unbounded_source_branches(
                    extract_sql, source_table
                )
                if unbounded_branches < 0:
                    errors.append(
                        "Aeolus source_table is not referenced: "
                        f"{extract_path}: {source_table}"
                    )
                elif unbounded_branches:
                    errors.append(
                        "Aeolus extract SQL has unbounded source branch: "
                        f"{extract_path}: {source_table}"
                    )
            errors.extend(
                f"layer violation: BI reads {source}: {extract_path}"
                for source in source_tables(extract_sql)
                if source.startswith("origin_log.")
            )
        except SQLParseError as error:
            errors.append(f"SQL parse error in {extract_path}: {error}")
    return sorted(set(errors))


def load_package_contract(
    package_dir: Path,
) -> tuple[dict[str, object], list[str]]:
    """Load the SQL-related JSON-compatible YAML package documents."""
    contract: dict[str, object] = {}
    errors: list[str] = []
    for name, (source_key, contract_key) in PACKAGE_CONTRACT_FILES.items():
        path = package_dir / name
        if not path.resolve().is_relative_to(package_dir.resolve()):
            errors.append(f"package path escapes root: {name}")
            continue
        if not path.is_file():
            errors.append(f"missing required file: {name}")
            continue
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            errors.append(f"invalid structured file: {name}: {error}")
            continue
        if not isinstance(document, dict):
            errors.append(
                f"invalid structured file: {name}: expected JSON object"
            )
            continue
        contract[contract_key] = document.get(source_key, [])
    evidence_path = package_dir / "evidence.yaml"
    if not evidence_path.resolve().is_relative_to(package_dir.resolve()):
        errors.append("package path escapes root: evidence.yaml")
    elif evidence_path.is_file():
        try:
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            if not isinstance(evidence, dict) or not isinstance(evidence.get("conclusion", {}), dict):
                raise ValueError("expected evidence and conclusion objects")
            contract["platform_evidence"] = evidence.get("platform_evidence", [])
            contract["invalidated_evidence_ids"] = evidence.get("conclusion", {}).get("invalidated_evidence_ids", [])
        except (OSError, UnicodeError, ValueError) as error:
            errors.append(f"invalid structured file: evidence.yaml: {error}")
    return contract, errors


def _write_sql(repo_root: Path, name: str, sql: str) -> None:
    (repo_root / name).write_text(sql.strip() + "\n", encoding="utf-8")


def _task(
    ddl_path: str = "ddl.sql",
    repo_path: str = "writer.sql",
    target_table: str = "demo.t",
    target_layer: str = "DWD",
) -> dict:
    return {
        "ddl_path": ddl_path,
        "repo_path": repo_path,
        "target_table": target_table,
        "target_layer": target_layer,
        "partition": {"field": "dt", "expression": "${date}"},
    }


def _assert_has_error(errors: list[str], expected: str) -> None:
    assert any(expected in error for error in errors), errors


def run_self_tests() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_root = Path(temp_dir)
        _write_sql(
            repo_root,
            "ddl.sql",
            """
            CREATE TABLE demo.t (`a` STRING, `b` BIGINT)
            PARTITIONED BY (`dt` STRING);
            """,
        )
        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT b, a FROM demo.source;
            """,
        )
        contract = {"tasks": [_task()], "datasets": []}
        errors = validate_sql_contract(contract, repo_root)
        _assert_has_error(errors, "DDL/INSERT column order mismatch")

    stripped = strip_sql_comments(
        "SELECT '-- kept', '/* kept */', a -- removed\n"
        "FROM demo.t /* removed */;"
    )
    assert "'-- kept'" in stripped
    assert "'/* kept */'" in stripped
    assert "removed" not in stripped

    assert ddl_columns(
        """
        CREATE TABLE demo.t (
          `a` STRING COMMENT 'comma, kept',
          b DECIMAL(10, 2),
          c STRUCT<x:STRING,y:BIGINT>
        ) PARTITIONED BY (`dt` STRING);
        """
    ) == ["a", "b", "c"]

    cte_writer = """
        WITH staged AS (
          SELECT x, y FROM demo.source
        )
        INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
        SELECT staged.x AS a, CAST(y AS BIGINT) b
        FROM staged;
    """
    assert insert_projection(cte_writer) == ["a", "b"]
    assert source_tables(cte_writer) == ["demo.source"]

    with tempfile.TemporaryDirectory() as temp_dir:
        repo_root = Path(temp_dir)
        _write_sql(
            repo_root,
            "ddl.sql",
            """
            CREATE TABLE demo.t (`a` STRING, `b` BIGINT)
            PARTITIONED BY (`dt` STRING);
            """,
        )
        _write_sql(
            repo_root,
            "writer.sql",
            """
            WITH staged AS (
              SELECT a, b FROM dwd.source
            )
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT a, CAST(b AS BIGINT) AS b FROM staged;
            """,
        )
        contract = {"tasks": [_task(target_layer="DWS")], "datasets": []}
        timezone_error = (
            "Dorado Writer must set spark.sql.session.timeZone=UTC"
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root), timezone_error
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            -- SET spark.sql.session.timeZone=UTC;
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT a, CAST(b AS BIGINT) AS b FROM dwd.source;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root), timezone_error
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            SeT  spark . SQL . session . TimeZone = utc ;
            WITH staged AS (
              SELECT a, b FROM dwd.source
            )
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT a, CAST(b AS BIGINT) AS b FROM staged;
            """,
        )
        assert validate_sql_contract(contract, repo_root) == []

        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT INTO TABLE demo.t PARTITION (dt = '${date}')
            SELECT a, b FROM dwd.source;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "INSERT must use INSERT OVERWRITE",
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT * FROM dwd.source;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "production SELECT * is forbidden",
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT s.a, s.b FROM dwd.source s CROSS JOIN dim.constants c;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "unconditional CROSS JOIN is forbidden",
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT s.a, s.b FROM dwd.source s JOIN dim.constants c ON 1 = 1;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "ON 1=1 is forbidden",
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT OVERWRITE TABLE demo.t
            SELECT a, b FROM dwd.source;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "missing ${date} partition",
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT a, b FROM origin_log.events;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "layer violation",
        )

        _write_sql(
            repo_root,
            "writer.sql",
            """
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT a + 1, b FROM dwd.source;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "SQL parse error",
        )

    with tempfile.TemporaryDirectory() as temp_dir:
        repo_root = Path(temp_dir)
        contract = {
            "tasks": [
                _task(repo_path="missing.sql"),
                _task(
                    ddl_path="other-ddl.sql",
                    repo_path="missing.sql",
                    target_table="demo.other",
                ),
            ],
            "datasets": [],
        }
        errors = validate_sql_contract(contract, repo_root)
        _assert_has_error(errors, "repo_path does not exist: missing.sql")
        _assert_has_error(errors, "repo_path maps to multiple tasks: missing.sql")

    with tempfile.TemporaryDirectory() as temp_dir:
        repo_root = Path(temp_dir)
        _write_sql(
            repo_root,
            "ddl.sql",
            """
            CREATE TABLE demo.t (`a` STRING, `b` BIGINT)
            PARTITIONED BY (`dt` STRING);
            """,
        )
        _write_sql(
            repo_root,
            "writer.sql",
            """
            SET spark.sql.session.timeZone=UTC;
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT a, b FROM dwd.source;
            """,
        )
        task = _task()
        task.update(
            {"action": "UPDATE", "platform_identifier": "123"}
        )
        contract = {"tasks": [task], "datasets": []}
        metadata_path = repo_root / "dorado" / "tasks_metadata.json"
        metadata_path.parent.mkdir()
        metadata_path.write_text(
            json.dumps(
                {
                    "tasks": [
                        {"taskId": 123, "repoPath": "other/writer.sql"}
                    ]
                }
            ),
            encoding="utf-8",
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "Dorado metadata repoPath mismatch",
        )

        metadata_path.write_text(
            json.dumps(
                {
                    "tasks": [
                        {"taskId": 123, "repoPath": "writer.sql"},
                        {"taskId": "123", "repoPath": "writer.sql"},
                    ]
                }
            ),
            encoding="utf-8",
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "taskId must match exactly one metadata task",
        )

        metadata_path.write_text(
            json.dumps(
                {
                    "tasks": [
                        {"taskId": 123, "repoPath": "writer.sql"}
                    ]
                }
            ),
            encoding="utf-8",
        )
        assert validate_sql_contract(contract, repo_root) == []

        task["action"] = "CREATE"
        task["platform_identifier"] = None
        metadata_path.unlink()
        assert validate_sql_contract(contract, repo_root) == []

    with tempfile.TemporaryDirectory() as temp_dir:
        repo_root = Path(temp_dir)
        _write_sql(
            repo_root,
            "ddl.sql",
            """
            CREATE TABLE demo.t (`a` STRING, `b` BIGINT)
            PARTITIONED BY (`dt` STRING);
            """,
        )
        _write_sql(
            repo_root,
            "writer.sql",
            """
            SET spark.sql.session.timeZone=UTC;
            INSERT OVERWRITE TABLE demo.t PARTITION (dt = '${date}')
            SELECT a, b FROM dwd.source;
            """,
        )
        task = _task()
        task["target_asset_id"] = "asset.target"
        contract = {
            "tasks": [task],
            "datasets": [],
            "field_mappings": [
                {
                    "target_asset_id": "asset.target",
                    "target_field": "a",
                    "ordinal": 2,
                    "partition": False,
                },
                {
                    "target_asset_id": "asset.target",
                    "target_field": "b",
                    "ordinal": 1,
                    "partition": False,
                },
                {
                    "target_asset_id": "asset.target",
                    "target_field": "dt",
                    "ordinal": 3,
                    "partition": True,
                },
            ],
        }
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "field_mappings/DDL column order mismatch",
        )

        contract["field_mappings"] = [
            {
                "target_asset_id": "asset.target",
                "target_field": "b",
                "ordinal": 2,
                "partition": False,
            },
            {
                "target_asset_id": "asset.target",
                "target_field": "dt",
                "ordinal": 3,
                "partition": True,
            },
            {
                "target_asset_id": "asset.target",
                "target_field": "a",
                "ordinal": 1,
                "partition": False,
            },
        ]
        assert validate_sql_contract(contract, repo_root) == []

        contract["assets"] = [
            {
                "id": "asset.writer",
                "repo_path": "writer.sql",
                "content_sha256": "0" * 64,
            },
            {
                "id": "asset.remote",
                "repo_path": None,
                "content_sha256": None,
            },
        ]
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "asset content_sha256 mismatch",
        )

        contract["assets"][0]["content_sha256"] = hashlib.sha256(
            (repo_root / "writer.sql").read_bytes()
        ).hexdigest()
        assert validate_sql_contract(contract, repo_root) == []

        contract["assets"][0]["repo_path"] = "missing.sql"
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "asset repo_path does not exist",
        )

    with tempfile.TemporaryDirectory() as temp_dir:
        repo_root = Path(temp_dir)
        _write_sql(
            repo_root,
            "extract.sql",
            """
            SELECT a, b FROM dws.source
            WHERE dt = '${date}';
            """,
        )
        dataset = {
            "id": "dataset.demo",
            "extract_sql_path": "extract.sql",
            "partition_filter": "dt = '${date}'",
            "source_table": "dws.source",
        }
        contract = {"tasks": [], "datasets": [dataset]}
        assert validate_sql_contract(contract, repo_root) == []

        _write_sql(
            repo_root,
            "extract.sql",
            """
            SELECT a, b FROM dws.source
            WHERE dt = '${date}' OR 1 = 1;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "Aeolus extract SQL missing dt = '${date}'",
        )

        _write_sql(
            repo_root,
            "extract.sql",
            """
            SELECT a, b FROM dws.source
            WHERE status = 'ready' AND (dt = '${date}' OR 1 = 1);
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "Aeolus extract SQL missing dt = '${date}'",
        )

        dataset["partition_filter"] = (
            "status = 'ready' AND dt = '${date}'"
        )
        _write_sql(
            repo_root,
            "extract.sql",
            """
            SELECT a, b FROM dws.source
            WHERE status = 'ready' AND dt = '${date}' AND a > 0;
            """,
        )
        assert validate_sql_contract(contract, repo_root) == []

        dataset["partition_filter"] = "dt = '${biz_date}'"
        _write_sql(repo_root, "extract.sql", "SELECT a, b FROM dws.source;")
        errors = validate_sql_contract(contract, repo_root)
        _assert_has_error(
            errors,
            "Aeolus partition_filter must be dt = '${date}'",
        )
        _assert_has_error(
            errors,
            "Aeolus extract SQL missing dt = '${date}'",
        )

        dataset["partition_filter"] = "dt = '${date}'"
        dataset["source_table"] = "dws.source"
        _write_sql(
            repo_root,
            "extract.sql",
            """
            SELECT a, b FROM dws.source WHERE dt = '${date}'
            UNION ALL
            SELECT a, b FROM dws.source;
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "Aeolus extract SQL has unbounded source branch",
        )

        _write_sql(
            repo_root,
            "extract.sql",
            """
            SELECT s.a, s.b
            FROM dws.source s
            JOIN dws.other o ON s.a = o.a
            WHERE o.dt = '${date}';
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "Aeolus extract SQL has unbounded source branch",
        )

        _write_sql(
            repo_root,
            "extract.sql",
            """
            SELECT a, b FROM dws.other WHERE dt = '${date}';
            """,
        )
        _assert_has_error(
            validate_sql_contract(contract, repo_root),
            "Aeolus source_table is not referenced",
        )

    script_path = Path(__file__).resolve()
    missing_package = subprocess.run(
        [sys.executable, str(script_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert missing_package.returncode == 1, missing_package

    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        package_dir = root / "package"
        repo_root = root / "repo"
        package_dir.mkdir()
        repo_root.mkdir()
        documents = {
            "dorado-task-spec.yaml": {"tasks": []},
            "aeolus-spec.yaml": {"datasets": []},
            "field-mapping.yaml": {"fields": []},
            "asset-inventory.yaml": {"assets": []},
        }
        for name, document in documents.items():
            (package_dir / name).write_text(
                json.dumps(document) + "\n", encoding="utf-8"
            )
        passed = subprocess.run(
            [
                sys.executable,
                str(script_path),
                str(package_dir),
                "--repo-root",
                str(repo_root),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert passed.returncode == 0, passed
        assert passed.stdout.strip() == "PASS", passed

        (package_dir / "asset-inventory.yaml").unlink()
        failed = subprocess.run(
            [
                sys.executable,
                str(script_path),
                str(package_dir),
                "--repo-root",
                str(repo_root),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert failed.returncode == 1, failed
        assert "asset-inventory.yaml" in failed.stdout, failed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("package_dir", nargs="?")
    parser.add_argument("--repo-root")
    args = parser.parse_args()
    if args.self_test:
        run_self_tests()
        print("PASS validate_sql_contract self-tests")
        return
    errors: list[str] = []
    if args.package_dir is None:
        errors.append("missing package_dir")
    if args.repo_root is None:
        errors.append("missing --repo-root")
    if errors:
        for error in errors:
            print(error)
        raise SystemExit(1)
    package_dir = Path(args.package_dir)
    repo_root = Path(args.repo_root)
    if not package_dir.is_dir():
        errors.append(f"package_dir does not exist: {args.package_dir}")
    if not repo_root.is_dir():
        errors.append(f"repo_root does not exist: {args.repo_root}")
    if not errors:
        contract, load_errors = load_package_contract(package_dir)
        errors.extend(load_errors)
        errors.extend(validate_sql_contract(contract, repo_root))
    if errors:
        for error in sorted(set(errors)):
            print(error)
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
