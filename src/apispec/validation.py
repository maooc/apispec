"""Validation module for OpenAPI specifications."""

from __future__ import annotations

import re
import typing
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apispec.core import APISpec


@dataclass
class ValidationError:
    """Represents a validation error with location information."""

    message: str
    location: str | None = None
    path: str | None = None
    method: str | None = None
    field: str | None = None

    def __str__(self) -> str:
        parts = []
        if self.path:
            parts.append(f"path='{self.path}'")
        if self.method:
            parts.append(f"method='{self.method}'")
        if self.field:
            parts.append(f"field='{self.field}'")
        if self.location:
            parts.append(f"location='{self.location}'")
        
        location_str = f" ({', '.join(parts)})" if parts else ""
        return f"{self.message}{location_str}"


@dataclass
class ValidationWarning:
    """Represents a validation warning with location information."""

    message: str
    location: str | None = None
    path: str | None = None
    method: str | None = None
    field: str | None = None

    def __str__(self) -> str:
        parts = []
        if self.path:
            parts.append(f"path='{self.path}'")
        if self.method:
            parts.append(f"method='{self.method}'")
        if self.field:
            parts.append(f"field='{self.field}'")
        if self.location:
            parts.append(f"location='{self.location}'")
        
        location_str = f" ({', '.join(parts)})" if parts else ""
        return f"{self.message}{location_str}"


@dataclass
class ValidationResult:
    """Result of spec validation containing errors and warnings."""

    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationWarning] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        """Returns True if there are no errors."""
        return len(self.errors) == 0

    def add_error(
        self,
        message: str,
        *,
        location: str | None = None,
        path: str | None = None,
        method: str | None = None,
        field: str | None = None,
    ) -> None:
        """Add an error to the result."""
        self.errors.append(
            ValidationError(
                message=message,
                location=location,
                path=path,
                method=method,
                field=field,
            )
        )

    def add_warning(
        self,
        message: str,
        *,
        location: str | None = None,
        path: str | None = None,
        method: str | None = None,
        field: str | None = None,
    ) -> None:
        """Add a warning to the result."""
        self.warnings.append(
            ValidationWarning(
                message=message,
                location=location,
                path=path,
                method=method,
                field=field,
            )
        )

    def merge(self, other: "ValidationResult") -> None:
        """Merge another ValidationResult into this one."""
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)


PATH_PARAM_PATTERN = re.compile(r"\{([^}]+)\}")

OPENAPI_V3_ONLY_FIELDS = {
    "requestBody": "requestBody is only available in OpenAPI 3.x",
    "content": "content is only available in OpenAPI 3.x",
    "callbacks": "callbacks are only available in OpenAPI 3.x",
    "links": "links are only available in OpenAPI 3.x (in responses)",
}


def extract_path_params(path_template: str) -> set[str]:
    """Extract path parameter names from a path template.

    :param path_template: Path template like '/users/{id}/posts/{post_id}'
    :return: Set of parameter names
    """
    return set(PATH_PARAM_PATTERN.findall(path_template))


def get_declared_path_params(
    path_item: dict,
    operation: dict | None = None,
    spec_dict: dict | None = None,
) -> set[str]:
    """Get declared path parameter names from path-level and operation-level parameters.

    :param path_item: Path item object
    :param operation: Operation object (optional)
    :param spec_dict: Full spec dictionary for resolving $ref
    :return: Set of declared path parameter names
    """
    declared_params: set[str] = set()

    def _extract_from_parameters(parameters: list) -> None:
        for param in parameters:
            if isinstance(param, dict):
                if "$ref" in param:
                    resolved = resolve_ref(param["$ref"], spec_dict) if spec_dict else None
                    if resolved and resolved.get("in") == "path" and "name" in resolved:
                        declared_params.add(resolved["name"])
                elif param.get("in") == "path" and "name" in param:
                    declared_params.add(param["name"])

    if "parameters" in path_item:
        _extract_from_parameters(path_item["parameters"])

    if operation and "parameters" in operation:
        _extract_from_parameters(operation["parameters"])

    return declared_params


def validate_path_parameters(
    paths: dict,
    result: ValidationResult,
    spec_dict: dict | None = None,
) -> None:
    """Validate that all path template parameters are declared.

    :param paths: Paths dictionary from spec
    :param result: ValidationResult to accumulate errors/warnings
    :param spec_dict: Full spec dictionary for resolving $ref
    """
    for path_template, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        template_params = extract_path_params(path_template)
        
        methods = ["get", "put", "post", "delete", "options", "head", "patch", "trace"]
        
        for method in methods:
            if method not in path_item:
                continue
            
            operation = path_item[method]
            if not isinstance(operation, dict):
                continue

            declared_params = get_declared_path_params(path_item, operation, spec_dict)

            missing_params = template_params - declared_params
            for param_name in missing_params:
                result.add_error(
                    f"Path parameter '{param_name}' in path template is not declared in parameters",
                    path=path_template,
                    method=method,
                    field="parameters",
                )

            extra_params = declared_params - template_params
            for param_name in extra_params:
                result.add_warning(
                    f"Path parameter '{param_name}' is declared but not found in path template",
                    path=path_template,
                    method=method,
                    field="parameters",
                )


def validate_operation_ids(
    paths: dict,
    result: ValidationResult,
) -> None:
    """Validate that all operationIds are unique.

    :param paths: Paths dictionary from spec
    :param result: ValidationResult to accumulate errors/warnings
    """
    operation_id_locations: dict[str, list[tuple[str, str]]] = {}

    for path_template, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        methods = ["get", "put", "post", "delete", "options", "head", "patch", "trace"]
        
        for method in methods:
            if method not in path_item:
                continue
            
            operation = path_item[method]
            if not isinstance(operation, dict):
                continue

            operation_id = operation.get("operationId")
            if operation_id:
                if operation_id not in operation_id_locations:
                    operation_id_locations[operation_id] = []
                operation_id_locations[operation_id].append((path_template, method))

    for operation_id, locations in operation_id_locations.items():
        if len(locations) > 1:
            location_strs = [
                f"{method.upper()} {path}" for path, method in locations
            ]
            result.add_error(
                f"Duplicate operationId '{operation_id}' found in: {', '.join(location_strs)}",
                field="operationId",
            )


def resolve_ref(ref: str, spec_dict: dict) -> dict | None:
    """Resolve a $ref to its target component.

    :param ref: Reference string like '#/components/schemas/Pet'
    :param spec_dict: Full spec dictionary
    :return: Referenced component or None if not found
    """
    if not ref.startswith("#/"):
        return None

    parts = ref[2:].split("/")
    current = spec_dict

    for part in parts:
        if not isinstance(current, dict):
            return None
        if part not in current:
            return None
        current = current[part]

    return current if isinstance(current, dict) else None


def collect_refs(obj: typing.Any, refs: set[str]) -> None:
    """Recursively collect all $ref values from an object.

    :param obj: Object to search for refs
    :param refs: Set to collect ref strings into
    """
    if isinstance(obj, dict):
        if "$ref" in obj and isinstance(obj["$ref"], str):
            refs.add(obj["$ref"])
        for value in obj.values():
            collect_refs(value, refs)
    elif isinstance(obj, list):
        for item in obj:
            collect_refs(item, refs)


def validate_refs(
    spec_dict: dict,
    result: ValidationResult,
) -> None:
    """Validate that all $ref pointers resolve to existing components.

    :param spec_dict: Full spec dictionary
    :param result: ValidationResult to accumulate errors/warnings
    """
    refs: set[str] = set()
    collect_refs(spec_dict, refs)

    valid_prefixes_v2 = [
        "#/definitions/",
        "#/parameters/",
        "#/responses/",
        "#/securityDefinitions/",
    ]
    
    valid_prefixes_v3 = [
        "#/components/schemas/",
        "#/components/responses/",
        "#/components/parameters/",
        "#/components/examples/",
        "#/components/requestBodies/",
        "#/components/headers/",
        "#/components/securitySchemes/",
        "#/components/links/",
        "#/components/callbacks/",
    ]

    for ref in refs:
        resolved = resolve_ref(ref, spec_dict)
        if resolved is None:
            valid_prefixes = valid_prefixes_v2 + valid_prefixes_v3
            is_valid_format = any(ref.startswith(prefix) for prefix in valid_prefixes)
            
            if is_valid_format:
                result.add_error(
                    f"$ref '{ref}' points to a component that does not exist",
                    field="$ref",
                    location=ref,
                )
            else:
                result.add_warning(
                    f"$ref '{ref}' has an unrecognized format",
                    field="$ref",
                    location=ref,
                )


def validate_openapi_version_fields(
    spec_dict: dict,
    openapi_major_version: int,
    result: ValidationResult,
) -> None:
    """Validate that fields match the OpenAPI version.

    :param spec_dict: Full spec dictionary
    :param openapi_major_version: Major version (2 or 3)
    :param result: ValidationResult to accumulate errors/warnings
    """
    if openapi_major_version >= 3:
        return

    def _check_v3_fields(obj: typing.Any, path: str, location_ctx: dict) -> None:
        if isinstance(obj, dict):
            for key, value in obj.items():
                current_path = f"{path}.{key}" if path else key
                
                if key in OPENAPI_V3_ONLY_FIELDS:
                    result.add_error(
                        f"'{key}' field is only supported in OpenAPI 3.x, found in OpenAPI 2.x spec",
                        location=current_path,
                        field=key,
                        path=location_ctx.get("path"),
                        method=location_ctx.get("method"),
                    )
                
                if key == "responses" and isinstance(value, dict):
                    for code, response in value.items():
                        if code != "default":
                            try:
                                int(code)
                            except (ValueError, TypeError):
                                if openapi_major_version < 3:
                                    result.add_warning(
                                        f"Non-integer response code '{code}' is not recommended in OpenAPI 2.x",
                                        location=f"{current_path}.{code}",
                                        field="responses",
                                        path=location_ctx.get("path"),
                                        method=location_ctx.get("method"),
                                    )
                
                if key in ("get", "put", "post", "delete", "options", "head", "patch", "trace"):
                    location_ctx["method"] = key
                    location_ctx["path"] = location_ctx.get("current_path", "")
                
                _check_v3_fields(value, current_path, location_ctx)
                
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                _check_v3_fields(item, f"{path}[{i}]", location_ctx)

    paths = spec_dict.get("paths", {})
    for path_template, path_item in paths.items():
        if isinstance(path_item, dict):
            location_ctx: dict[str, str | None] = {"path": path_template, "method": None, "current_path": path_template}
            _check_v3_fields(path_item, f"paths.{path_template}", location_ctx)


def validate_spec(spec: "APISpec") -> ValidationResult:
    """Validate an APISpec object.

    Performs the following validations:
    - Path parameter declarations match path templates
    - operationId uniqueness
    - $ref resolution
    - OpenAPI version-specific field validation

    :param spec: APISpec instance to validate
    :return: ValidationResult containing errors and warnings
    """
    result = ValidationResult()
    
    spec_dict = spec.to_dict()
    
    paths = spec_dict.get("paths", {})
    
    validate_path_parameters(paths, result, spec_dict)
    
    validate_operation_ids(paths, result)
    
    validate_refs(spec_dict, result)
    
    validate_openapi_version_fields(spec_dict, spec.openapi_version.major, result)

    return result
