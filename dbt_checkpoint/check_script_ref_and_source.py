import argparse
import os
import re
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.check_script_has_no_table_name import replace_comments
from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_filenames,
    get_manifest_node_from_file_path,
    red,
)


def obj_exists_in_manifest(
    obj_name: str,
    manifest_sources: Dict[str, Any],
    manifest_nodes: Dict[str, Any],
    is_source: bool = False,
) -> bool:
    if is_source:
        lookup_obj = manifest_sources
    else:
        lookup_obj = manifest_nodes
    for _, value in lookup_obj.items():
        lookup_name = value.get("unique_id")
        if obj_name == lookup_name:
            return True
    return False


def check_refs_sources(paths: Sequence[str], manifest: Dict[str, Any]) -> Dict[
    str, Any]:
    # Get manifest sources and nodes
    manifest_sources = manifest.get("sources", {})
    manifest_nodes = manifest.get("nodes", {})

    status_code = 0
    errors = []

    # Pattern to find ref() and source() calls
    # ref('model_name') or ref('package', 'model_name')
    # source('source_name', 'table_name')
    ref_pattern = re.compile(r"(?:ref|source)\s*\([^)]+\)")

    for path in paths:
        with open(path, "r") as f:
            content = f.read()

        # Remove comments
        content = replace_comments(content)

        # Find all ref and source calls
        matches = ref_pattern.findall(content)

        for match in matches:
            # Parse the match to determine if it's a ref or source call
            if match.startswith("ref"):
                # Extract model name(s) from ref()
                # ref('model') or ref('package', 'model')
                args_match = re.search(r"ref\s*\(([^)]+)\)", match)
                if args_match:
                    args = args_match.group(1).split(",")
                    if len(args) == 1:
                        model_name = args[0].strip().strip("'\"")
                        # Check if it exists in manifest nodes
                        unique_id = f"model.{model_name}"
                        if not obj_exists_in_manifest(
                            unique_id, manifest_sources, manifest_nodes, is_source=False
                        ):
                            errors.append(
                                f"ref('{model_name}') not found in manifest"
                            )
                            status_code = 1
                    else:
                        package = args[0].strip().strip("'\"")
                        model_name = args[1].strip().strip("'\"")
                        # Check if it exists in manifest nodes
                        unique_id = f"model.{package}.{model_name}"
                        if not obj_exists_in_manifest(
                            unique_id, manifest_sources, manifest_nodes, is_source=False
                        ):
                            errors.append(
                                f"ref('{package}', '{model_name}') not found in manifest"
                            )
                            status_code = 1
            elif match.startswith("source"):
                # Extract source name and table name from source()
                # source('source_name', 'table_name')
                args_match = re.search(r"source\s*\(([^)]+)\)", match)
                if args_match:
                    args = args_match.group(1).split(",")
                    if len(args) == 2:
                        source_name = args[0].strip().strip("'\"")
                        table_name = args[1].strip().strip("'\"")
                        # Check if it exists in manifest sources
                        unique_id = f"source.{source_name}.{table_name}"
                        if not obj_exists_in_manifest(
                            unique_id, manifest_sources, manifest_nodes, is_source=True
                        ):
                            errors.append(
                                f"source('{source_name}', '{table_name}') not found in manifest"
                            )
                            status_code = 1

    return {"status_code": status_code, "errors": errors}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    script_args = vars(args)

    start_time = time.time()
    hook_properties = check_refs_sources(paths=args.filenames, manifest=manifest)
    end_time = time.time()

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": " Check the script has only existing refs and sources.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
