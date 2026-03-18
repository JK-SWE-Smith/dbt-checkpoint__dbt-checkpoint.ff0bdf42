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


def has_table_name(sql: str, filename: str, dotless: Optional[bool] = False) -> Tuple[int, Set[str]]:
    """Check if SQL uses source() or ref() macros for all tables."""
    # Replace comments to avoid false positives
    sql = replace_comments(sql)
    # Replace string literals to avoid false positives
    sql = replace_string_literals(sql)
    # Add spaces to make tokenization easier
    sql = add_space_to_parenthesis(sql)
    sql = add_space_to_braces(sql)
    sql = add_space_to_source_ref(sql)
    
    # Split into tokens
    tokens = re.split(REGEX_SPLIT, sql)
    tokens = [t for t in tokens if t]
    
    tables = set()
    # Keywords that indicate a table name follows
    table_keywords = ["from", "join", "into", "update"]
    
    # Iterate through tokens to find table references
    for prev, cur, nxt in prev_cur_next_iter(tokens):
        if cur in table_keywords and nxt:
            # Skip if next token is a subquery or special keyword
            if nxt in IGNORE_WORDS or nxt == "(":
                continue
            # Skip if using source() or ref() macros
            if nxt in ["source", "ref"]:
                continue
            # Skip if it's a join keyword
            if nxt in ["cross", "inner", "left", "right", "outer", "full", "natural"]:
                continue
            
            # Get the actual table name (handle aliases)
            table_name = nxt
            
            # If dotless is False, check for schema qualification (must have a dot)
            if not dotless:
                # Check if table name contains a dot (schema.table)
                if "." not in table_name:
                    tables.add(table_name)
            else:
                # When dotless is True, we only flag if not using source/ref
                # But we already checked for source/ref above
                # So add any table that's not using source/ref
                tables.add(table_name)
    
    # Also check for tables in USING clause (for JOINs)
    for prev, cur, nxt in prev_cur_next_iter(tokens):
        if cur == "using" and nxt and nxt not in IGNORE_WORDS and nxt != "(":
            if nxt not in ["source", "ref"]:
                if not dotless or "." not in nxt:
                    tables.add(nxt)
    
    # Determine status code
    status_code = 1 if tables else 0
    
    return status_code, tables


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--ignore-dotless-table",
        action="store_true",
        help="Ignore tables without schema qualification (no dots)",
    )

    args = parser.parse_args(argv)
    status_code = 0

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    script_args = vars(args)

    start_time = time.time()
    for filename in args.filenames:
        sql = Path(filename).read_text()
        status_code_file, tables = has_table_name(
            sql, filename, args.ignore_dotless_table
        )
        if status_code_file:
            result = "\n- ".join(list(tables))  # pragma: no mutate
            print(
                f"{red(filename)}: "
                f"does not use source() or ref() macros for tables:\n",
                f"- {yellow(result)}",
            )
            status_code = status_code_file

    end_time = time.time()

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": (
                "Check the script has no table name "
                "(is not using source() or ref() macro for all tables)."
            ),  # pragma: no mutate
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
