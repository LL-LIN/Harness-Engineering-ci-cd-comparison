"""
Include module for Mini CI/CD Pipeline Engine.

This module handles loading and merging sub-pipeline configurations
from include directives in the main pipeline configuration file.
Supports recursive includes with cycle detection and depth limiting.
"""

from pathlib import Path
from typing import List, Dict, Any, Set
import yaml
import logging

logger = logging.getLogger(__name__)

# Maximum recursion depth for nested includes
MAX_INCLUDE_DEPTH = 5


def load_included_pipeline(
    file_path: Path,
    base_dir: Path,
    visited: Set[str],
    depth: int
) -> List[Dict[str, Any]]:
    """
    Load a pipeline config from an include file and return its stages.

    Args:
        file_path: Path to the include file (can be relative or absolute).
        base_dir: Base directory for resolving relative paths.
        visited: Set of visited file paths (for cycle detection).
        depth: Current recursion depth.

    Returns:
        List of stage dictionaries from the included file.

    Raises:
        FileNotFoundError: If include file does not exist.
        ValueError: If recursion depth exceeded or cycle detected.
    """
    if depth > MAX_INCLUDE_DEPTH:
        raise ValueError(f"Maximum include recursion depth ({MAX_INCLUDE_DEPTH}) exceeded")

    # Resolve absolute path
    abs_path = file_path if file_path.is_absolute() else base_dir / file_path
    abs_path = abs_path.resolve()

    # Cycle detection
    path_key = str(abs_path)
    if path_key in visited:
        raise ValueError(f"Circular include detected: {path_key}")
    visited.add(path_key)

    # Check file exists
    if not abs_path.exists():
        raise FileNotFoundError(f"Include file not found: {abs_path}")

    # Load YAML
    with open(abs_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    if not isinstance(config, dict):
        raise ValueError(f"Invalid config format in {abs_path}")

    # Get stages from included file
    pipeline_config = config.get('pipeline', {})
    stages = pipeline_config.get('stages', [])

    # Process nested includes
    nested_includes = pipeline_config.get('include', [])
    if nested_includes:
        nested_base = abs_path.parent
        nested_stages = []
        for include_path_str in nested_includes:
            nested_stages.extend(
                load_included_pipeline(
                    Path(include_path_str), nested_base, visited, depth + 1
                )
            )
        # Nested includes come first
        stages = nested_stages + stages

    logger.debug(f"Loaded {len(stages)} stage(s) from {abs_path}")
    return stages


def merge_pipeline_config(
    main_config: Dict[str, Any],
    config_dir: Path
) -> Dict[str, Any]:
    """
    Process include directives and merge stages into main config.

    Args:
        main_config: The main pipeline configuration dictionary.
        config_dir: Directory containing the main config file.

    Returns:
        Modified config with all stages merged.

    Raises:
        ValueError: If duplicate stage names found.
        FileNotFoundError: If include file not found.
    """
    pipeline_config = main_config.get('pipeline', {})
    includes = pipeline_config.get('include', [])

    if not includes:
        return main_config

    # Load all included stages
    all_included_stages = []
    visited = set()

    for include_path_str in includes:
        included_stages = load_included_pipeline(
            Path(include_path_str), config_dir, visited, depth=1
        )
        all_included_stages.extend(included_stages)

    # Merge: included stages first, then main stages
    main_stages = pipeline_config.get('stages', [])
    merged_stages = all_included_stages + main_stages

    # Check for duplicate stage names
    stage_names = [s.get('name') for s in merged_stages if s.get('name')]
    if len(stage_names) != len(set(stage_names)):
        raise ValueError("Duplicate stage names found after include merge")

    logger.info(f"Merged {len(all_included_stages)} included stage(s) with {len(main_stages)} main stage(s)")

    # Update config
    pipeline_config['stages'] = merged_stages
    main_config['pipeline'] = pipeline_config

    return main_config
