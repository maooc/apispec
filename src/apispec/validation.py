"""OpenAPI spec validation utilities."""

from __future__ import annotations

import re
import typing
from dataclasses import dataclass, field
from typing import Any

if typing.TYPE_CHECKING:
    from .core import APISpec, Components


@dataclass
class ValidationResult:
    """Result of validating an OpenAPI spec.

    :param errors: List of error messages
    :param warnings: List of warning messages
    """

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Return True if there are no errors."""
        return len(self.errors) == 0


def validate_spec(spec: APISpec, result: ValidationResult) -> None:
    """Validate the OpenAPI spec (built-in rules only).

    This function performs built-in validation checks on the spec.
    Plugin validation hooks should be called separately by the caller.

    :param spec: The APISpec instance to validate
    :param result: ValidationResult to append errors and warnings to
    """
    # Get the spec dict for validation
    spec_dict = spec.to_dict()
    openapi_major = spec.openapi_version.major

    # Validate path parameters for each operation
    _validate_path_parameters(spec, spec_dict, result)

    # Validate operationId uniqueness
    _validate_operation_ids(spec_dict, result)

    # Validate $ref references
    _validate_refs(spec, spec_dict, result)

    # Validate version-specific fields (OpenAPI 2/3 compatibility)
    _validate_version_fields(spec_dict, openapi_major, result)


def _validate_path_parameters(
    spec: APISpec, spec_dict: dict, result: ValidationResult
) -> None:
    """Validate that path template parameters are declared for each operation.

    For each path and each operation, check that:
    1. All path template parameters {param} are declared in path-level or operation-level parameters
    2. Warn about path parameters that don't appear in the template
    """
    paths = spec_dict.get("paths", {})
    components = spec.components

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        # Extract path template parameters like {param}
        template_params = set(re.findall(r"\{(\w+)\}", path))

        # Get path-level parameters
        path_level_params: list[dict] = path_item.get("parameters", [])
        if not isinstance(path_level_params, list):
            path_level_params = []

        # Get path-level path parameters
        path_level_path_params = _get_path_params(path_level_params, components)

        # Check each operation
        for method, operation in path_item.items():
            if method.startswith("x-") or not isinstance(operation, dict):
                continue
            if method in ("parameters", "summary", "description", "servers"):
                continue

            context = f"{method.upper()} {path}"

            # Get operation-level parameters
            op_params = operation.get("parameters", [])
            if not isinstance(op_params, list):
                op_params = []

            # Get operation-level path parameters
            op_level_path_params = _get_path_params(op_params, components)

            # Combine path and operation level path parameters
            all_declared_path_params = path_level_path_params | op_level_path_params

            # Check for missing path parameters
            for template_param in template_params:
                if template_param not in all_declared_path_params:
                    result.errors.append(
                        f"Path parameter '{{{template_param}}}' in path '{path}' "
                        f"is not declared in parameters for {context}"
                    )

            # Check for extra path parameters in operation (warning)
            for param_name in op_level_path_params:
                if param_name not in template_params:
                    result.warnings.append(
                        f"Path parameter '{param_name}' (in=path) in {context} "
                        f"does not appear in path template '{path}'"
                    )

        # Check for extra path parameters at path level (warning)
        for param_name in path_level_path_params:
            if param_name not in template_params:
                result.warnings.append(
                    f"Path parameter '{param_name}' (in=path) in path '{path}' "
                    f"does not appear in path template '{path}'"
                )


def _get_path_params(params: list[dict], components: Components | None) -> set[str]:
    """Extract path parameter names from a list of parameters."""
    path_params: set[str] = set()
    for param in params:
        param_name, param_in = _get_param_info(param, components)
        if param_name and param_in == "path":
            path_params.add(param_name)
    return path_params


def _get_param_info(
    param: dict | str, components: Components | None = None
) -> tuple[str | None, str | None]:
    """Extract parameter name and location from parameter dict or ref.

    Returns (name, in) tuple. For $ref parameters, looks up the component
    to get the actual parameter info.
    """
    if isinstance(param, dict):
        if "$ref" in param:
            # For $ref parameters, try to look up the component
            if components is not None:
                ref_path = param["$ref"]
                # Extract component name from ref path
                # Format: #/parameters/Name or #/components/parameters/Name
                if "/parameters/" in ref_path:
                    param_name = ref_path.split("/parameters/")[-1]
                    # Check if parameter exists and get its 'in' value
                    if param_name in components.parameters:
                        param_def = components.parameters[param_name]
                        return param_def.get("name"), param_def.get("in")
                    # Also check lazy parameters
                    if param_name in components.parameters_lazy:
                        param_def = components.parameters_lazy[param_name]
                        return param_def.get("name"), param_def.get("in")
            return None, None
        return param.get("name"), param.get("in")
    return None, None


def _validate_operation_ids(spec_dict: dict, result: ValidationResult) -> None:
    """Validate that operationIds are globally unique."""
    paths = spec_dict.get("paths", {})
    operation_ids: dict[str, list[tuple[str, str]]] = {}  # id -> [(path, method)]

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        for method, operation in path_item.items():
            if method.startswith("x-") or not isinstance(operation, dict):
                continue
            if method in ("parameters", "summary", "description", "servers"):
                continue

            operation_id = operation.get("operationId")
            if operation_id:
                if operation_id not in operation_ids:
                    operation_ids[operation_id] = []
                operation_ids[operation_id].append((path, method))

    for operation_id, locations in operation_ids.items():
        if len(locations) > 1:
            location_str = ", ".join([f"{m.upper()} {p}" for p, m in locations])
            result.errors.append(
                f"Duplicate operationId '{operation_id}' found at: {location_str}"
            )


def _validate_refs(
    spec: APISpec, spec_dict: dict, result: ValidationResult
) -> None:
    """Validate that all $ref references point to existing components."""
    components = spec.components
    openapi_major = spec.openapi_version.major

    # Build a set of all valid refs
    valid_refs = _build_valid_refs(components, openapi_major)

    # Recursively find and validate all $ref values in spec
    _validate_refs_in_object(spec_dict, valid_refs, "", result)


def _build_valid_refs(components: Components, openapi_major: int) -> set[str]:
    """Build a set of valid $ref paths for all registered components."""
    valid_refs: set[str] = set()

    # Include both regular and lazy registered components
    for name in components.schemas:
        valid_refs.add(_build_ref_path("schema", openapi_major, name))
    for name in components.schemas_lazy:
        valid_refs.add(_build_ref_path("schema", openapi_major, name))

    for name in components.responses:
        valid_refs.add(_build_ref_path("response", openapi_major, name))
    for name in components.responses_lazy:
        valid_refs.add(_build_ref_path("response", openapi_major, name))

    for name in components.parameters:
        valid_refs.add(_build_ref_path("parameter", openapi_major, name))
    for name in components.parameters_lazy:
        valid_refs.add(_build_ref_path("parameter", openapi_major, name))

    if openapi_major >= 3:
        for name in components.headers:
            valid_refs.add(_build_ref_path("header", openapi_major, name))
        for name in components.headers_lazy:
            valid_refs.add(_build_ref_path("header", openapi_major, name))

        for name in components.examples:
            valid_refs.add(_build_ref_path("example", openapi_major, name))
        for name in components.examples_lazy:
            valid_refs.add(_build_ref_path("example", openapi_major, name))

        for name in components.links:
            valid_refs.add(_build_ref_path("link", openapi_major, name))
        for name in components.links_lazy:
            valid_refs.add(_build_ref_path("link", openapi_major, name))

    for name in components.security_schemes:
        valid_refs.add(_build_ref_path("security_scheme", openapi_major, name))

    return valid_refs


def _build_ref_path(component_type: str, openapi_major: int, name: str) -> str:
    """Build the full $ref path for a component."""
    from .utils import COMPONENT_SUBSECTIONS

    subsection = COMPONENT_SUBSECTIONS[openapi_major][component_type]
    if openapi_major >= 3:
        return f"#/components/{subsection}/{name}"
    else:
        return f"#/{subsection}/{name}"


def _validate_refs_in_object(
    obj: Any, valid_refs: set[str], path: str, result: ValidationResult
) -> None:
    """Recursively validate $ref values in an object."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            current_path = f"{path}.{key}" if path else key
            if key == "$ref" and isinstance(value, str):
                if value not in valid_refs:
                    # Provide helpful context in error message
                    result.errors.append(
                        f"Invalid $ref '{value}' at '{current_path}': "
                        f"referenced component does not exist"
                    )
            elif isinstance(value, (dict, list)):
                _validate_refs_in_object(value, valid_refs, current_path, result)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            current_path = f"{path}[{i}]"
            _validate_refs_in_object(item, valid_refs, current_path, result)


def _validate_version_fields(
    spec_dict: dict, openapi_major: int, result: ValidationResult
) -> None:
    """Validate version-specific field usage.

    For OpenAPI 2.0: scan entire spec for forbidden fields (requestBody, content, callbacks, links)
    For OpenAPI 3.0+: validate response codes
    """
    if openapi_major < 3:
        # OpenAPI 2.0: scan entire spec for forbidden fields
        _validate_openapi2_forbidden_fields(spec_dict, result)
    else:
        # OpenAPI 3.0+: validate response codes
        _validate_openapi3_response_codes(spec_dict, result)


def _validate_openapi2_forbidden_fields(spec_dict: dict, result: ValidationResult) -> None:
    """Scan entire spec for OpenAPI 2.0 forbidden fields."""
    paths = spec_dict.get("paths", {})

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        for method, operation in path_item.items():
            if method.startswith("x-") or not isinstance(operation, dict):
                continue
            if method in ("parameters", "summary", "description", "servers"):
                continue

            context = f"{method.upper()} {path}"

            # Check for requestBody
            if "requestBody" in operation:
                result.errors.append(
                    f"Invalid field 'requestBody' in {context}: "
                    f"not allowed in OpenAPI 2.0 (use 'parameters' with 'in: body' instead)"
                )

            # Check for callbacks
            if "callbacks" in operation:
                result.errors.append(
                    f"Invalid field 'callbacks' in {context}: "
                    f"not allowed in OpenAPI 2.0"
                )

            # Check responses for content and links
            responses = operation.get("responses", {})
            for code, response in responses.items():
                if not isinstance(response, dict):
                    continue

                # Check for content
                if "content" in response:
                    result.errors.append(
                        f"Invalid field 'content' in response {code} of {context}: "
                        f"not allowed in OpenAPI 2.0 (use 'schema' instead)"
                    )

                # Check for links
                if "links" in response:
                    result.errors.append(
                        f"Invalid field 'links' in response {code} of {context}: "
                        f"not allowed in OpenAPI 2.0"
                    )

    # Also check components/responses for OpenAPI 2.0
    # In OAS2, responses are at top level
    responses = spec_dict.get("responses", {})
    for response_name, response in responses.items():
        if not isinstance(response, dict):
            continue

        # Check for content in component responses
        if "content" in response:
            result.errors.append(
                f"Invalid field 'content' in response component '{response_name}': "
                f"not allowed in OpenAPI 2.0 (use 'schema' instead)"
            )

        # Check for links in component responses
        if "links" in response:
            result.errors.append(
                f"Invalid field 'links' in response component '{response_name}': "
                f"not allowed in OpenAPI 2.0"
            )


def _validate_openapi3_response_codes(spec_dict: dict, result: ValidationResult) -> None:
    """Validate response codes for OpenAPI 3.0+."""
    paths = spec_dict.get("paths", {})

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        for method, operation in path_item.items():
            if method.startswith("x-") or not isinstance(operation, dict):
                continue
            if method in ("parameters", "summary", "description", "servers"):
                continue

            context = f"{method.upper()} {path}"
            responses = operation.get("responses", {})

            for code in responses.keys():
                if code == "default":
                    continue
                try:
                    int_code = int(code)
                    if not (100 <= int_code <= 599):
                        result.warnings.append(
                            f"Unusual HTTP status code '{code}' in {context}: "
                            f"expected 100-599 or 'default'"
                        )
                except (ValueError, TypeError):
                    result.errors.append(
                        f"Invalid response code '{code}' in {context}: "
                        f"must be a valid HTTP status code or 'default'"
                    )
