import argparse
import itertools
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, Generator, Optional, Sequence, Set, Tuple

from dbt_checkpoint.check_script_has_no_table_name import has_table_name
from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest


def get_ref_from_name(
    manifest: Dict[str, Any], tables: Set[str]
) -> Generator[Tuple[str, str], None, None]:
    table_names = {table.split(".")[-1]: table for table in tables}
    models = manifest.get("nodes", {})
    for _, value in models.items():
        # model name has to be unique
        model_name = value.get("alias")
        table = table_names.pop(model_name, None)
        if table:
            tables.remove(table)
            model_ref = "{{ ref('%s') }}" % model_name
            yield (table, model_ref)


def get_source_from_name(
    manifest: Dict[str, Any], tables: Set[str]
) -> Generator[Tuple[str, str], None, None]:
    if tables:
        table_names = {table: set(table.split(".")) for table in tables}
        sources = manifest.get("sources", {})
        for _, value in sources.items():
            source = {value.get("database"), value.get("schema"), value.get("name")}
            table = None  # pragma: no mutate
            for table_name, table_split in table_names.items():
                if source.issuperset(table_split):
                    table = table_name
            if table:
                tables.remove(table)
                source_ref = "{{ source('%s', '%s') }}" % (
                    value.get("source_name"),
                    value.get("name"),
                )
                yield (table, source_ref)


def get_unknown_source(tables: Set[str]) -> Generator[Tuple[str, str], None, None]:
    for table in tables:
        table_split = table.split(".")
        if len(table_split) > 1:
            source_name = table_split[-2]
            table_name = table_split[-1]
            print(
                f"Unable to find {table} in models or sources. "
                f"It probably means that does not exists. Trying "
                f"to replace {table} with source('{source_name}', "
                f"'{table_name}')"
            )
            source_ref = "{{ source('%s', '%s') }}" % (source_name, table_name)
            yield (table, source_ref)
        else:
            print(f"Unable to replace table {table} with ref or source.")


def main(argv: Optional[Sequence[str]]=None) ->int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    tracking = dbtCheckpointTracking()
    if args.dbt_checkpoint_debug:
        tracking.set_debug()

    tables = has_table_name(args.filenames, manifest)
    if not tables:
        return 0

    # Get ref from model names
    tables_remaining = set(tables)
    replacements = list(get_ref_from_name(manifest, tables_remaining))

    # Get source from source names
    tables_remaining = tables_remaining - {t[0] for t in replacements}
    replacements.extend(get_source_from_name(manifest, tables_remaining))

    # Get unknown sources
    tables_remaining = tables_remaining - {t[0] for t in replacements}
    replacements.extend(get_unknown_source(tables_remaining))

    for table, model_ref in replacements:
        for filename in args.filenames:
            with open(filename, "r") as f:
                content = f.read()
            # Replace table name with model_ref
            # The table could be in different formats (with or without schema)
            new_content = content.replace(table, model_ref)
            if new_content != content:
                with open(filename, "w") as f:
                    f.write(new_content)
                tracking.track_modification()

    return 0


if __name__ == "__main__":
    exit(main())
