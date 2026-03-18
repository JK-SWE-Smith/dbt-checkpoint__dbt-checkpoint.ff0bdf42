import argparse
import os
import re
import time
from pathlib import Path
from typing import Generator, Optional, Sequence, Set, Tuple, List

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    red,
    yellow,
)

REGEX_COMMENTS = r"(?<=(\/\*|\{#))((.|[\r\n])+?)(?=(\*+\/|#\}))|[ \t]*--.*"
REGEX_SPLIT = r"[\s]+"
IGNORE_WORDS = ["", "(", "{{", "{", "null"]  # pragma: no mutate
REGEX_PARENTHESIS = r"([\(\)])"  # pragma: no mutate
REGEX_BRACES = r"([\{\}])"  # pragma: no mutate

# Add these new constants with type annotations
COMMON_SQL_FUNCTIONS: List[str] = ["extract", "substring", "trim", "unnest", "filter"]
ALLOWED_FROM_CONTEXTS: List[str] = ["distinct", "position", "unnest"]
REGEX_STRING_LITERALS = r"'(?:[^']|'')*'"


def prev_cur_next_iter(
    sql: Sequence[str],
) -> Generator[Tuple[Optional[str], str, Optional[str]], None, None]:
    sql_iter = iter(sql)
    prev = None
    cur = next(sql_iter).lower()
    try:
        while True:
            nxt = next(sql_iter).lower()  # pragma: no mutate
            yield prev, cur, nxt
            prev = cur
            cur = nxt
    except StopIteration:
        yield prev, cur, None


def replace_comments(sql: str) -> str:
    return re.sub(REGEX_COMMENTS, "", sql)


def add_space_to_parenthesis(sql: str) -> str:
    return re.sub(REGEX_PARENTHESIS, r" \1 ", sql)


def add_space_to_braces(sql: str) -> str:
    return re.sub(REGEX_BRACES, r" \1 ", sql)


def add_space_to_source_ref(sql: str) -> str:
    return sql.replace("{{", "{{ ").replace("}}", " }}")


def replace_string_literals(sql: str) -> str:
    """Replace string literals with placeholders to avoid false positives."""
    return re.sub(REGEX_STRING_LITERALS, "''", sql)


def has_table_name(
    sql: str,
    filename: str,
    dotless: Optional[bool] = False,
) -> Tuple[int, Set[str]]:
    status_code = 0
    sql_clean = replace_comments(sql)
    # Replace string literals with empty strings to avoid detecting 'foo from bar'
    sql_clean = replace_string_literals(sql_clean)
    sql_clean = add_space_to_parenthesis(sql_clean)
    sql_clean = add_space_to_braces(sql_clean)
    sql_clean = add_space_to_source_ref(sql_clean)
    sql_split = re.split(REGEX_SPLIT, sql_clean)
    tables = set()
    cte = set()

    # Keep track of function context
    inside_function = False
    is_distinct_context = False

    for i, (prev, cur, nxt) in enumerate(prev_cur_next_iter(sql_split)):
        # Track "IS DISTINCT FROM" expressions
        if (
            prev
            and prev.lower() == "is"
            and cur
            and cur.lower() == "distinct"
            and nxt
            and nxt.lower() == "from"
        ):
            is_distinct_context = True
        elif is_distinct_context and prev and prev.lower() == "from":
            # We've processed the token after FROM in an IS DISTINCT FROM expression
            is_distinct_context = False
            continue

        # Check if we're entering a function call
        if cur and nxt and nxt == "(" and cur.lower() in COMMON_SQL_FUNCTIONS:
            inside_function = True

        # Exit function context when we see the closing parenthesis
        if cur == ")" and inside_function:
            inside_function = False

        # Handle table references, with additional context checks
        if (
            prev
            and prev.lower() in ["from", "join"]
            and cur
            and cur.lower() not in IGNORE_WORDS
        ):
            # Skip if inside a function that commonly uses FROM
            if inside_function:
                continue

            # Skip if this matches common non-table FROM patterns
            if cur.lower() in ALLOWED_FROM_CONTEXTS:
                continue

            # Skip if in an "IS DISTINCT FROM" expression
            if is_distinct_context:
                continue

            # Look ahead to check for "DISTINCT FROM" pattern
            if (
                cur.lower() == "distinct"
                and i + 1 < len(sql_split)
                and sql_split[i + 1].lower() == "from"
            ):
                continue

            table = cur.lower().strip().replace(",", "")
            if dotless and "." not in table:
                pass
            else:
                tables.add(table)

        if (
            cur.lower() == "as" and nxt and nxt[0] == "(" and prev not in IGNORE_WORDS
        ):  # pragma: no mutate
            cte.add(prev.lower() if prev else prev)

    table_names = tables.difference(cte)
    if table_names:
        status_code = 1
    return status_code, table_names


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    parser.add_argument(
        "--dotless",
        action="store_true",
        default=False,
        help="Check dotless table names",
    )
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    sql_files = manifest.get("nodes", {}).values()
    status_code = 0

    for node in sql_files:
        if not isinstance(node, dict):
            continue
        resource_type = node.get("resource_type")
        if resource_type not in ["model", "analysis", "exposure"]:
            continue

        sql = node.get("raw_sql") or node.get("compiled_code", "")
        if not sql:
            continue

        file_name = node.get("unique_id", "")
        file_status, _ = has_table_name(sql, file_name, args.dotless)

        if file_status:
            status_code = file_status

    return status_code


if __name__ == "__main__":
    exit(main())
