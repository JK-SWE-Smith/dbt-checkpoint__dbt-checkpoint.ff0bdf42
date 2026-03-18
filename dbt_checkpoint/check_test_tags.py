import argparse
import os
import time
from itertools import groupby
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    ParseDict,
    Test,
    add_default_args,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
    get_parent_childs,
)


def validate_tags(paths: Sequence[str], manifest: Dict[str, Any], tags:
    Sequence[str], exclude_pattern: str, include_disabled: bool=False) -> int:
    """Check that models have at least one of the required tags."""
    # Get models from manifest
    models = get_models(manifest, include_disabled)

    # Get model SQLs (the actual .sql files)
    model_sqls = get_model_sqls(paths, exclude_pattern)

    # If no model SQLs found, return success
    if not model_sqls:
        return 0

    # Get parent-child relationships to find which models correspond to the paths
    parent_childs = get_parent_childs(manifest, paths, exclude_pattern)

    # If no parent_childs found, return success
    if not parent_childs:
        return 0

    # Create a set of tags for faster lookup
    tags_set = set(tags)

    # Check each model for required tags
    status_code = 0
    for child, parents in parent_childs.items():
        model = models.get(child)
        if model is None:
            continue

        model_tags = model.get("tags", [])
        # Check if model has at least one of the required tags
        if not set(model_tags).intersection(tags_set):
            print(f"Model {child} does not have any of the required tags: {tags}")
            status_code = 1

    return status_code



def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--tags",
        nargs="+",
        required=True,
        help="List of valid tags",
    )
    parser.add_argument(
        "--exclude",
        default="",
        help="Exclude pattern for files",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled models",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest()

    paths = get_missing_file_paths(
        [],
        manifest,
        extensions=[".sql", ".yml", ".yaml"],
        exclude_pattern=args.exclude,
    )

    status_code = validate_tags(
        paths=paths,
        manifest=manifest,
        tags=args.tags,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )

    return status_code


if __name__ == "__main__":
    exit(main())
