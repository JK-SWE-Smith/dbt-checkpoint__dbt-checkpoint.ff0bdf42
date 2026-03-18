import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence, Set, Tuple

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_catalog_args,
    add_default_args,
    get_dbt_catalog,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
    red,
    yellow,
)


def compare_columns(
    catalog_columns: Dict[str, Any], model_columns: Dict[str, Any]
) -> Tuple[Set[str], Set[str]]:
    catalog_cols = {col.lower() for col in catalog_columns.keys()}
    model_cols = {col.lower() for col in model_columns.keys()}
    model_only = model_cols.difference(catalog_cols)
    catalog_only = catalog_cols.difference(model_cols)
    return model_only, catalog_only


def check_model_columns(paths: Sequence[str], manifest: Dict[str, Any],
    catalog: Dict[str, Any], exclude_pattern: str, include_disabled: bool=False
    ) ->int:
    """Check that all columns in the model SQL are present in the catalog."""
    # Get missing file paths
    missing = get_missing_file_paths(paths, manifest)
    if missing:
        for path in missing:
            print(f"Missing file: {path}")
        return 1

    # Get models from manifest
    models = get_models(
        manifest,
        paths,
        exclude_pattern,
        include_disabled,
    )

    # Get model SQLs
    model_sqls = get_model_sqls(paths, manifest)

    status_code = 0
    for model in models:
        model_name = model.get("name")
        unique_id = model.get("unique_id")

        # Get catalog columns for this model
        catalog_columns = catalog.get("nodes", {}).get(unique_id, {}).get("columns", {})
        
        # Get model columns from SQL
        model_sql = model_sqls.get(model_name, "")
        model_columns = _get_columns_from_sql(model_sql)

        # Compare columns
        model_only, catalog_only = compare_columns(catalog_columns, model_columns)

        # Report discrepancies
        if model_only or catalog_only:
            status_code = 1
            print(f"{red('ERROR:')} {model_name}:")
            if model_only:
                print(f"  {yellow('Columns in model but not in catalog:')} {', '.join(sorted(model_only))}")
            if catalog_only:
                print(f"  {yellow('Columns in catalog but not in model:')} {', '.join(sorted(catalog_only))}")

    return status_code


def _get_columns_from_sql(sql: str) -> Dict[str, Any]:
    """Extract column definitions from SQL model."""
    columns = {}
    
    # Remove comments
    lines = sql.split('\n')
    clean_lines = []
    for line in lines:
        # Remove single-line comments
        if '--' in line:
            line = line[:line.index('--')]
        clean_lines.append(line)
    
    sql = '\n'.join(clean_lines)
    
    # Find CREATE TABLE or INSERT INTO statements
    # Look for column definitions in the format: column_name dtype
    import re
    
    # Pattern to match column definitions in CREATE TABLE or CTAS
    # Matches: column_name dtype [constraints]
    # This handles common cases like: id integer, name varchar(100), etc.
    column_pattern = re.compile(
        r'^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+'
        r'(?:(?:tinyint|smallint|int|integer|bigint|float|double|decimal|numeric|'
        r'varchar|char|text|boolean|date|timestamp|timestamptz|datetime|'
        r'varbinary|binary|blob|json|jsonb|array|map|struct|uuid|integer|int64|int32|float64|float32|string)'
        r'(?:\([^)]*\))?)',
        re.IGNORECASE | re.MULTILINE
    )
    
    # Also handle SELECT-based models (views)
    # Look for SELECT ... column_name AS ... or just column_name
    select_pattern = re.compile(
        r'(?:^|,\s*)'
        r'(?:\w+\.)?([a-zA-Z_][a-zA-Z0-9_]*)'
        r'(?:\s+as\s+\w+)?',
        re.IGNORECASE | re.MULTILINE
    )
    
    # Try to find CREATE TABLE first
    create_match = re.search(r'create\s+table\s+(?:if\s+not\s+exists\s+)?\w+', sql, re.IGNORECASE)
    
    if create_match:
        # This is a CREATE TABLE statement
        # Find the column list between parentheses
        # Look for the opening parenthesis after CREATE TABLE
        start = create_match.end()
        # Find the matching closing parenthesis
        paren_depth = 0
        col_start = None
        col_end = None
        
        for i, char in enumerate(sql[start:], start):
            if char == '(':
                if paren_depth == 0:
                    col_start = i + 1
                paren_depth += 1
            elif char == ')':
                paren_depth -= 1
                if paren_depth == 0:
                    col_end = i
                    break
        
        if col_start and col_end:
            col_section = sql[col_start:col_end]
            # Find column names (first word in each line or after comma)
            for line in col_section.split(','):
                line = line.strip()
                if not line or line.upper().startswith('PRIMARY KEY') or line.upper().startswith('FOREIGN KEY'):
                    continue
                # Get the first word as column name
                col_match = re.match(r'^([a-zA-Z_][a-zA-Z0-9_]*)', line, re.IGNORECASE)
                if col_match:
                    col_name = col_match.group(1).lower()
                    columns[col_name] = {}
    else:
        # Try SELECT statement
        select_match = re.search(r'select\s+(.+?)\s+from\s+', sql, re.IGNORECASE | re.DOTALL)
        if select_match:
            select_cols = select_match.group(1)
            # Handle * case
            if '*' in select_cols:
                # Can't determine columns from SELECT *
                pass
            else:
                # Split by comma, but be careful with functions
                cols = []
                depth = 0
                current = ''
                for char in select_cols:
                    if char == '(':
                        depth += 1
                        current += char
                    elif char == ')':
                        depth -= 1
                        current += char
                    elif char == ',' and depth == 0:
                        cols.append(current.strip())
                        current = ''
                    else:
                        current += char
                if current.strip():
                    cols.append(current.strip())
                
                for col in cols:
                    # Extract column name (handle AS alias)
                    col = col.strip()
                    as_match = re.search(r'\s+as\s+(\w+)$', col, re.IGNORECASE)
                    if as_match:
                        col_name = as_match.group(1).lower()
                    else:
                        # Get the last identifier (could be table.column)
                        ident_match = re.findall(r'(?:^|\.)([a-zA-Z_][a-zA-Z0-9_]*)', col, re.IGNORECASE)
                        if ident_match:
                            col_name = ident_match[-1].lower()
                        else:
                            # First word
                            first_match = re.match(r'^([a-zA-Z_][a-zA-Z0-9_]*)', col, re.IGNORECASE)
                            if first_match:
                                col_name = first_match.group(1).lower()
                            else:
                                continue
                    if col_name:
                        columns[col_name] = {}

    return columns


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_catalog_args(parser)

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    try:
        catalog = get_dbt_catalog(args)
    except JsonOpenError as e:
        print(f"Unable to load catalog file ({e})")
        return 1

    start_time = time.time()
    status_code = check_model_columns(
        paths=args.filenames,
        manifest=manifest,
        catalog=catalog,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check model has all columns",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
