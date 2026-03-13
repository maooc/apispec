"""Validation utilities for OpenAPI specs."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, Dict, List, Tuple

from .exceptions import OpenAPIError
from .plugin import BasePlugin

# 路径参数正则表达式
PATH_PARAM_PATTERN = re.compile(r"\{([^}]+)\}")

# OpenAPI 2 不允许的字段
OPENAPI2_DISALLOWED_FIELDS = {
    "requestBody",
    "content",
    "callbacks",
    "links",
}

def validate_spec(
    spec_dict: Dict[str, Any],
    openapi_version: int,
    components: Dict[str, Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Validate an OpenAPI spec.

    :param dict spec_dict: The OpenAPI spec as a dict
    :param int openapi_version: The OpenAPI major version (2 or 3)
    :param dict components: The components dict
    :return: Tuple of (errors, warnings)
    """
    errors = []
    warnings = []

    # 收集所有 operationId
    operation_ids = {}

    # 校验路径和操作
    paths = spec_dict.get("paths", {})
    for path, path_item in paths.items():
        # 校验路径参数
        validate_path_parameters(path, path_item, components, errors)

        # 校验操作
        for method, operation in path_item.items():
            if method in ["get", "put", "post", "delete", "options", "head", "patch", "trace"]:
                # 校验 operationId 唯一性
                validate_operation_id(operation, path, method, operation_ids, errors)

                # 校验 OpenAPI 版本字段
                validate_openapi_version_fields(operation, openapi_version, path, method, errors)

                # 校验 $ref 引用
                validate_refs(operation, components, openapi_version, path, method, errors)

    # 全局 $ref 校验
    def validate_global_refs(obj, context=None):
        if context is None:
            context = {}
        
        if not isinstance(obj, dict):
            return
        
        # 检查 $ref
        if "$ref" in obj:
            ref = obj["$ref"]
            # 解析 $ref
            parts = ref.split("/")
            if len(parts) < 3:
                errors.append({
                    "type": "invalid_ref",
                    "message": f"Invalid $ref format: {ref}",
                    "context": context,
                })
                return

            # 提取组件类型和名称
            if openapi_version == 3:
                if parts[1] != "components":
                    errors.append({
                        "type": "invalid_ref",
                        "message": f"Invalid $ref format: {ref}",
                        "context": context,
                    })
                    return
                component_type = parts[2]
                component_name = parts[3]
            else:  # OpenAPI 2
                component_type = parts[1]
                component_name = parts[2]

            # 检查组件是否存在
            if component_type not in components or component_name not in components[component_type]:
                errors.append({
                    "type": "ref_component_not_found",
                    "message": f"Component '{component_name}' not found in '{component_type}'",
                    "context": context,
                    "ref": ref,
                })
                return

        # 递归检查其他字段
        for key, value in obj.items():
            new_context = context.copy()
            new_context[key] = value
            if isinstance(value, dict):
                validate_global_refs(value, new_context)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    list_context = new_context.copy()
                    list_context[i] = item
                    if isinstance(item, dict):
                        validate_global_refs(item, list_context)

    # 校验全局 $ref
    validate_global_refs(spec_dict)



    return errors, warnings

def validate_path_parameters(
    path: str,
    path_item: Dict[str, Any],
    components: Dict[str, Dict[str, Any]],
    errors: List[Dict[str, Any]],
) -> None:
    """Validate path parameters.

    :param str path: The path template
    :param dict path_item: The path item
    :param dict components: The components dict
    :param list errors: List to append errors to
    """
    # 提取路径模板中的参数
    path_params_in_template = set(PATH_PARAM_PATTERN.findall(path))

    # 收集所有 in=path 的参数
    path_params_in_spec = set()

    # 解析参数，支持 $ref 引用
    def resolve_param(param):
        if isinstance(param, dict):
            if "$ref" in param:
                # 解析 $ref
                ref = param["$ref"]
                parts = ref.split("/")
                if len(parts) >= 3:
                    if parts[1] == "components":
                        # OpenAPI 3
                        component_type = parts[2]
                        component_name = parts[3]
                    else:
                        # OpenAPI 2
                        component_type = parts[1]
                        component_name = parts[2]
                    
                    if component_type in components and component_name in components[component_type]:
                        return components[component_type][component_name]
            return param
        return param

    # 检查路径级参数
    for param in path_item.get("parameters", []):
        resolved_param = resolve_param(param)
        if isinstance(resolved_param, dict) and resolved_param.get("in") == "path":
            param_name = resolved_param.get("name")
            if param_name:
                path_params_in_spec.add(param_name)

    # 检查操作级参数
    for method in ["get", "put", "post", "delete", "options", "head", "patch", "trace"]:
        operation = path_item.get(method, {})
        for param in operation.get("parameters", []):
            resolved_param = resolve_param(param)
            if isinstance(resolved_param, dict) and resolved_param.get("in") == "path":
                param_name = resolved_param.get("name")
                if param_name:
                    path_params_in_spec.add(param_name)

    # 检查缺失的路径参数
    missing_params = path_params_in_template - path_params_in_spec
    if missing_params:
        errors.append({
            "type": "path_parameter_missing",
            "message": f"Path parameters {missing_params} in template not declared",
            "path": path,
        })

    # 检查多余的路径参数
    extra_params = path_params_in_spec - path_params_in_template
    if extra_params:
        errors.append({
            "type": "path_parameter_extra",
            "message": f"Path parameters {extra_params} declared but not in template",
            "path": path,
        })

def validate_operation_id(
    operation: Dict[str, Any],
    path: str,
    method: str,
    operation_ids: Dict[str, Tuple[str, str]],
    errors: List[Dict[str, Any]],
) -> None:
    """Validate operationId uniqueness.

    :param dict operation: The operation
    :param str path: The path
    :param str method: The HTTP method
    :param dict operation_ids: Dict to track operationIds
    :param list errors: List to append errors to
    """
    operation_id = operation.get("operationId")
    if operation_id:
        if operation_id in operation_ids:
            existing_path, existing_method = operation_ids[operation_id]
            errors.append({
                "type": "operation_id_duplicate",
                "message": f"operationId '{operation_id}' is duplicated",
                "path": path,
                "method": method,
                "existing_path": existing_path,
                "existing_method": existing_method,
            })
        else:
            operation_ids[operation_id] = (path, method)

def validate_openapi_version_fields(
    operation: Dict[str, Any],
    openapi_version: int,
    path: str,
    method: str,
    errors: List[Dict[str, Any]],
) -> None:
    """Validate OpenAPI version-specific fields.

    :param dict operation: The operation
    :param int openapi_version: The OpenAPI major version
    :param str path: The path
    :param str method: The HTTP method
    :param list errors: List to append errors to
    """
    if openapi_version == 2:
        # 检查 OpenAPI 2 不允许的字段
        def check_disallowed_fields(obj, parent_field=None):
            if isinstance(obj, dict):
                for field, value in obj.items():
                    full_field = f"{parent_field}.{field}" if parent_field else field
                    if field in OPENAPI2_DISALLOWED_FIELDS:
                        errors.append({
                            "type": "openapi2_disallowed_field",
                            "message": f"Field '{full_field}' is not allowed in OpenAPI 2",
                            "path": path,
                            "method": method,
                            "field": full_field,
                        })
                    check_disallowed_fields(value, full_field)
            elif isinstance(obj, list):
                for item in obj:
                    check_disallowed_fields(item, parent_field)
        
        check_disallowed_fields(operation)

    # 检查 responses 中的状态码
    responses = operation.get("responses", {})
    for code in responses:
        if openapi_version == 2 and code != "default":
            try:
                int(code)
            except ValueError:
                errors.append({
                    "type": "invalid_response_code",
                    "message": f"Non-integer response code '{code}' not allowed in OpenAPI 2",
                    "path": path,
                    "method": method,
                    "code": code,
                })

def validate_refs(
    obj: Dict[str, Any],
    components: Dict[str, Dict[str, Any]],
    openapi_version: int,
    path: str,
    method: str,
    errors: List[Dict[str, Any]],
    visited: set = None,
) -> None:
    """Validate $ref references.

    :param dict obj: The object to validate
    :param dict components: The components dict
    :param int openapi_version: The OpenAPI major version
    :param str path: The path
    :param str method: The HTTP method
    :param list errors: List to append errors to
    :param set visited: Set of visited references to avoid circular references
    """
    if visited is None:
        visited = set()

    if not isinstance(obj, dict):
        return

    # 检查 $ref
    if "$ref" in obj:
        ref = obj["$ref"]
        if ref in visited:
            # 避免循环引用导致的无限递归
            return
        visited.add(ref)

        # 解析 $ref
        parts = ref.split("/")
        if len(parts) < 3:
            errors.append({
                "type": "invalid_ref",
                "message": f"Invalid $ref format: {ref}",
                "path": path,
                "method": method,
            })
            return

        # 提取组件类型和名称
        if openapi_version == 3:
            if parts[1] != "components":
                errors.append({
                    "type": "invalid_ref",
                    "message": f"Invalid $ref format: {ref}",
                    "path": path,
                    "method": method,
                })
                return
            component_type = parts[2]
            component_name = parts[3]
        else:  # OpenAPI 2
            component_type = parts[1]
            component_name = parts[2]

        # 检查组件是否存在
        if component_type not in components or component_name not in components[component_type]:
            errors.append({
                "type": "ref_component_not_found",
                "message": f"Component '{component_name}' not found in '{component_type}'",
                "path": path,
                "method": method,
                "ref": ref,
            })
            return

        # 递归检查引用的组件
        validate_refs(
            components[component_type][component_name],
            components,
            openapi_version,
            path,
            method,
            errors,
            visited,
        )
        return

    # 递归检查其他字段
    for key, value in obj.items():
        if isinstance(value, dict):
            validate_refs(value, components, openapi_version, path, method, errors, visited)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    validate_refs(item, components, openapi_version, path, method, errors, visited)
