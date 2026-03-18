import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, FrozenSet, Optional, Sequence

from yaml import dump, safe_load

from dbt_checkpoint.check_script_ref_and_source import check_refs_sources
from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest


def create_missing_sources(
    sources: Dict[FrozenSet[str], Dict[str, str]], output_path: str
) -> Dict[str, Any]:
    status_code = 0
    if sources:
        status_code = 1
        for _, source in sources.items():
            source_name = source.get("source_name")
            table_name = source.get("table_name")
            path = Path(output_path)
            # is file and exists
            if path.is_file():
                schema = safe_load(path.open())
                schema_sources = schema.get("sources", [])
                seen = False  # pragma: no mutate
                for schema_source in schema_sources:
                    if schema_source.get("name") == source_name:
                        seen = True
                        tables = schema_source.setdefault("tables", [])
                        tables.append({"name": table_name})
                if not seen:  # pragma: no mutate
                    print(
                        f"Source `{source_name}` does not "
                        f"exists in `{output_path}`. Please create it "
                        f"before adding tables."
                    )
                with open(path, "w") as f:
                    print(f"Generating missing source `{source_name}.{table_name}`.")
                    dump(schema, f, default_flow_style=False, sort_keys=False)
            else:
                print(
                    f"Path `{output_path}` does not exists. "
                    f"Please create this file or change path."
                )
                return {"status_code": status_code}

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    tracking = dbtCheckpointTracking()

    refs, sources = check_refs_sources(args, manifest)

    result = create_missing_sources(sources, args.output)

    tracking.track()

    return result["status_code"]


if __name__ == "__main__":
    exit(main())
