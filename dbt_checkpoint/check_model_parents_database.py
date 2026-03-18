import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_filenames,
    get_missing_file_paths,
    get_models,
    get_parent_childs,
)


def check_parents_database(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    blacklist: Optional[Sequence[str]],
    whitelist: Optional[Sequence[str]],
    exclude_pattern: str,
    include_disabled: bool = False,
) -> int:
    paths = get_missing_file_paths(
        paths, manifest, [".sql"], exclude_pattern=exclude_pattern
    )

    status_code = 0
    sqls = get_filenames(paths, [".sql"])
    filenames = set(sqls.keys())
    blacklist = blacklist or []
    whitelist = whitelist or []

    # get manifest nodes that pre-commit found as changed
    models = get_models(manifest, filenames, include_disabled=include_disabled)

    for model in models:
        parents = list(
            get_parent_childs(
                manifest=manifest,
                obj=model,
                manifest_node="parent_map",
                node_types=["model", "source"],
            )
        )
        for parent in parents:
            db = parent.node.get("database")
            if (whitelist and db not in whitelist) or db in blacklist:
                status_code = 1
                print(
                    f"{model.model_name}: "
                    f"has parent {parent.node.get('name')} with invalid database "
                    f"{db}.",
                )
    return status_code


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--blacklist",
        nargs="+",
        help="Blacklist of databases to flag",
    )
    parser.add_argument(
        "--whitelist",
        nargs="+",
        help="Whitelist of allowed databases",
    )
    parser.add_argument(
        "--exclude-pattern",
        default="",
        help="Exclude patterns",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled models",
    )

    args = add_default_args(parser, argv)

    manifest = get_dbt_manifest(args)

    return check_parents_database(
        paths=args.filenames,
        manifest=manifest,
        blacklist=args.blacklist,
        whitelist=args.whitelist,
        exclude_pattern=args.exclude_pattern,
        include_disabled=args.include_disabled,
    )


if __name__ == "__main__":
    exit(main())
