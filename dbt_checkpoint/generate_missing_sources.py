import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, FrozenSet, Optional, Sequence

from yaml import dump, safe_load

from dbt_checkpoint.check_script_ref_and_source import check_refs_sources
from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest


def create_missing_sources(sources: Dict[FrozenSet[str], Dict[str, str]],
    output_path: str) -> Dict[str, Any]:
    """Create missing sources in the schema.yml file."""
    # Read existing schema file or create empty structure
    if os.path.exists(output_path):
        with open(output_path, "r") as f:
            schema_data = safe_load(f) or {}
    else:
        schema_data = {}

    # Ensure schema_data has the correct structure
    if not isinstance(schema_data, dict):
        schema_data = {}

    # Get existing sources
    existing_sources = schema_data.get("sources", [])

    # Track which source combinations we already have
    existing_source_keys = set()
    for source in existing_sources:
        if isinstance(source, dict):
            source_name = source.get("name", "")
            tables = source.get("tables", [])
            for table in tables:
                if isinstance(table, dict):
                    table_name = table.get("name", "")
                    if source_name and table_name:
                        existing_source_keys.add(frozenset({source_name, table_name}))

    # Identify missing sources
    missing_sources = []
    for source_key, source_info in sources.items():
        if source_key not in existing_source_keys:
            missing_sources.append((source_key, source_info))

    # Add missing sources to schema
    for source_key, source_info in missing_sources:
        source_key_list = list(source_key)
        source_name = source_info.get("name", source_key_list[0] if source_key_list else "")
        table_name = source_info.get("table_name", source_key_list[1] if len(source_key_list) > 1 else "")

        # Find or create the source entry
        source_entry = None
        for s in existing_sources:
            if s.get("name") == source_name:
                source_entry = s
                break

        if source_entry is None:
            source_entry = {"name": source_name, "tables": []}
            existing_sources.append(source_entry)

        # Add the table if it doesn't exist
        table_exists = any(
            t.get("name") == table_name
            for t in source_entry.get("tables", [])
        )
        if not table_exists:
            table_entry = {"name": table_name}
            source_entry["tables"].append(table_entry)

    # Write back to file
    schema_data["sources"] = existing_sources

    with open(output_path, "w") as f:
        dump(schema_data, f, default_flow_style=False)

    return {"status_code": 0 if not missing_sources else 1}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--schema-file",
        required=True,
        type=str,
        help="""Location of schema.yml file. Where new source tables should
        be created.
        """,
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    check_refs_sources_properties = check_refs_sources(
        paths=args.filenames, manifest=manifest
    )

    sources = check_refs_sources_properties.get("sources")

    hook_properties = create_missing_sources(sources, output_path=args.schema_file)
    end_time = time.time()

    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "If any source is missing this hook tries to create it.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )
    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
