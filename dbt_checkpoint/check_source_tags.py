import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_source_schemas,
)


def validate_tags(
    paths: Sequence[str], tags: Sequence[str], include_disabled: bool = False
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        schema_tags = set(schema.source_schema.get("tags", []))
        table_tags = set(schema.table_schema.get("tags", []))
        source_tags = schema_tags.union(table_tags)
        valid_tags = set(tags)
        if not source_tags.issubset(valid_tags):
            status_code = 1
            list_diff = list(source_tags.difference(valid_tags))
            result = "\n- ".join(list_diff)  # pragma: no mutate
            print(
                f"{schema.source_name}.{schema.table_name}: "
                f"has invalid tags:\n- {result}",
            )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser, ["tags", "paths"])
    args, argv = parser.parse_known_args(argv)

    manifest = get_dbt_manifest(args)

    tracking = dbtCheckpointTracking()

    tags = args.tags.split(",") if isinstance(args.tags, str) else args.tags

    result = validate_tags(
        paths=args.paths,
        tags=tags,
        include_disabled=args.include_disabled,
    )

    tracking.track(
        manifest=manifest,
        result=result,
    )

    return result["status_code"]


if __name__ == "__main__":
    exit(main())
