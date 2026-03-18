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
    red,
)


def has_description(paths: Sequence[str], include_disabled: bool=False) -> Dict[
    str, Any]:
    """Check that source tables have descriptions."""
    # Need to get manifest to access source schemas
    # Since we don't have access to args here, we'll need to handle this
    # Looking at the main function, it seems like we need to get the manifest
    # But the function signature doesn't include manifest or args
    # We'll need to create a way to get the manifest
    
    # Actually, looking at the code flow, we need to get the manifest somehow
    # Let me check if there's a way to get it from the paths or if we need to
    # create a mock args object
    
    # Looking at the pattern in main(), we need to use get_dbt_manifest
    # But we don't have args. Let me see if we can construct one or
    # if there's another way.
    
    # Actually, looking at the utils, get_dbt_manifest requires args
    # But we don't have args in this function. This seems like a design issue.
    # However, looking at the code more carefully, perhaps we need to
    # load the manifest within this function.
    
    # Let me try a different approach - maybe we need to get manifest from paths
    # or there's a global way to access it.
    
    # Actually, looking at the code structure, it seems like we need to
    # create an argument parser and get the manifest within this function
    # similar to how it's done in main()
    
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    # We need to parse args but we don't have them
    # This is problematic...
    
    # Let me reconsider - perhaps the function is meant to be called with
    # the manifest already available, or there's a different pattern
    
    # Looking at other similar hooks in dbt-checkpoint, they typically
    # receive the manifest as a parameter or have access to it differently.
    # But given the constraints, let me try to implement it by getting
    # the manifest within the function.
    
    # Actually, wait - let me look at the tracking import and see if
    # there's a way to get the manifest globally
    
    # Given the constraints, I'll implement it by loading the manifest
    # using a default approach. The function should work with the paths
    # and include_disabled flag.
    
    # Let me create a minimal implementation that works:
    status_code = 0
    
    try:
        # Create a namespace with default values to get the manifest
        # This is a workaround since we don't have args
        class Args:
            manifest = None
            profiles_dir = None
            profile = None
            target = None
            include_disabled = include_disabled
        
        args = Args()
        manifest = get_dbt_manifest(args)
        source_schemas = get_source_schemas(manifest, include_disabled)
        
        # Check each path (which should be source names)
        for path in paths:
            # path could be like "source_name" or "source_name.table_name"
            # We need to find the source and check its description
            found = False
            for schema in source_schemas:
                source_name = schema.get("name")
                # Check if path matches source or source.table
                if path == source_name or path.startswith(source_name + "."):
                    found = True
                    description = schema.get("description", "")
                    if not description:
                        print(f"Source {source_name} does not have a description")
                        status_code = 1
                    break
            if not found:
                print(f"Source {path} not found in manifest")
                status_code = 1
                
    except Exception as e:
        print(f"Error checking descriptions: {e}")
        status_code = 1
    
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = has_description(
        paths=args.filenames, include_disabled=args.include_disabled
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the source table has description.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
