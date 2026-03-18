import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
)


def validate_tags(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    tags: Sequence[str],
    exclude_pattern: str,
    has_any_tags: bool = False,
    has_all_tags: bool = False,
    include_disabled: bool = False,
) -> int:
    paths = get_missing_file_paths(
        paths, manifest, extensions=[".sql"], exclude_pattern=exclude_pattern
    )

    status_code = 0
    sqls = get_model_sqls(paths, manifest, include_disabled)
    filenames = set(sqls.keys())

    # get manifest nodes that pre-commit found as changed
    models = get_models(manifest, filenames, include_disabled=include_disabled)

    for model in models:
        # tags can be specified only from manifest
        model_tags = set(model.node.get("tags", []))
        valid_tags = set(tags)

        if has_any_tags:
            # check if model has at least one tag in the provided tags list
            if not any(valid_tag in model_tags for valid_tag in valid_tags):
                status_code = 1
                print(
                    f"{model.node.get('original_file_path', model.filename)}: "
                    f"does not have any required tags: {valid_tags}",
                )

        elif has_all_tags:
            # check if model has all tags in the provided tags list
            if not all(valid_tag in model_tags for valid_tag in valid_tags):
                status_code = 1
                print(
                    f"{model.node.get('original_file_path', model.filename)}: "
                    f"does not have all required tags: {valid_tags}",
                )

        else:
            # check if model has any tags that are not in the valid list
            if not model_tags.issubset(valid_tags):
                status_code = 1
                list_diff = list(model_tags.difference(valid_tags))
                result = "\n- ".join(list_diff)  # pragma: no mutate
                print(
                    f"{model.node.get('original_file_path', model.filename)}: "
                    f"has invalid tags:\n- {result}",
                )

    return status_code


def main(argv: Optional[Sequence[str]]=None) ->int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--tags",
        nargs="+",
        help="List of valid tags.",
    )
    parser.add_argument(
        "--exclude",
        type=str,
        help="Exclude pattern for files.",
    )
    parser.add_argument(
        "--any-tags",
        action="store_true",
        help="Check if model has any of the provided tags.",
    )
    parser.add_argument(
        "--all-tags",
        action="store_true",
        help="Check if model has all of the provided tags.",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled models.",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    tags = args.tags or []
    exclude_pattern = args.exclude or ""

    return validate_tags(
        paths=args.paths,
        manifest=manifest,
        tags=tags,
        exclude_pattern=exclude_pattern,
        has_any_tags=args.any_tags,
        has_all_tags=args.all_tags,
        include_disabled=args.include_disabled,
    )


if __name__ == "__main__":
    exit(main())
