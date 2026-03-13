"""Tests for validation module."""

from apispec import APISpec
from apispec.exceptions import OpenAPIError


def test_validate_path_parameters():
    """Test validation of path parameters."""
    # Test case 1: Missing path parameter
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    spec.path(
        path="/users/{user_id}",
        operations={
            "get": {
                "responses": {
                    "200": {
                        "description": "A user",
                    },
                },
            },
        },
    )

    result = spec.validate()
    assert len(result["errors"]) == 1
    assert result["errors"][0]["type"] == "path_parameter_missing"
    assert "user_id" in result["errors"][0]["message"]

    # Test case 2: Extra path parameter
    spec2 = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    spec2.path(
        path="/users",
        operations={
            "get": {
                "parameters": [
                    {
                        "name": "user_id",
                        "in": "path",
                        "required": True,
                        "schema": {
                            "type": "integer",
                        },
                    },
                ],
                "responses": {
                    "200": {
                        "description": "A user",
                    },
                },
            },
        },
    )

    result2 = spec2.validate()
    assert len(result2["errors"]) == 1
    assert result2["errors"][0]["type"] == "path_parameter_extra"
    assert "user_id" in result2["errors"][0]["message"]


def test_validate_operation_id():
    """Test validation of operationId uniqueness."""
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    spec.path(
        path="/users",
        operations={
            "get": {
                "operationId": "getUsers",
                "responses": {
                    "200": {
                        "description": "A list of users",
                    },
                },
            },
        },
    )

    spec.path(
        path="/users/{id}",
        operations={
            "get": {
                "operationId": "getUsers",  # Duplicate operationId
                "parameters": [
                    {
                        "name": "id",
                        "in": "path",
                        "required": True,
                        "schema": {
                            "type": "integer",
                        },
                    },
                ],
                "responses": {
                    "200": {
                        "description": "A user",
                    },
                },
            },
        },
    )

    result = spec.validate()
    assert len(result["errors"]) == 1
    assert result["errors"][0]["type"] == "operation_id_duplicate"
    assert "getUsers" in result["errors"][0]["message"]


def test_validate_openapi_version_fields():
    """Test validation of OpenAPI version-specific fields."""
    # Test OpenAPI 2 disallowed fields
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="2.0",
    )

    spec.path(
        path="/users",
        operations={
            "post": {
                "requestBody": {
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "name": {
                                        "type": "string",
                                    },
                                },
                            },
                        },
                    },
                },
                "responses": {
                    "201": {
                        "description": "Created",
                    },
                },
            },
        },
    )

    result = spec.validate()
    assert len(result["errors"]) == 2  # requestBody and content
    error_types = [error["type"] for error in result["errors"]]
    assert "openapi2_disallowed_field" in error_types


def test_validate_refs():
    """Test validation of $ref references."""
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    # Register a schema
    spec.components.schema("User", {
        "type": "object",
        "properties": {
            "id": {
                "type": "integer",
            },
            "name": {
                "type": "string",
            },
        },
    })

    # Test valid reference
    spec.path(
        path="/users",
        operations={
            "get": {
                "responses": {
                    "200": {
                        "description": "A list of users",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "array",
                                    "items": {
                                        "$ref": "#/components/schemas/User",
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    )

    result = spec.validate()
    assert len(result["errors"]) == 0

    # Test invalid reference
    spec2 = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    spec2.path(
        path="/users",
        operations={
            "get": {
                "responses": {
                    "200": {
                        "description": "A list of users",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "array",
                                    "items": {
                                        "$ref": "#/components/schemas/NonExistent",
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    )

    result2 = spec2.validate()
    assert len(result2["errors"]) == 2
    error_types = [error["type"] for error in result2["errors"]]
    assert "ref_component_not_found" in error_types
    error_messages = [error["message"] for error in result2["errors"]]
    assert any("NonExistent" in message for message in error_messages)


def test_validate_strict_mode():
    """Test validate method in strict mode."""
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    spec.path(
        path="/users/{user_id}",
        operations={
            "get": {
                "responses": {
                    "200": {
                        "description": "A user",
                    },
                },
            },
        },
    )

    # Should raise OpenAPIError in strict mode
    try:
        spec.validate(strict=True)
        assert False, "Should have raised OpenAPIError"
    except OpenAPIError:
        pass


def test_validate_plugin_hook():
    """Test plugin validation hook."""
    from apispec.plugin import BasePlugin

    class TestPlugin(BasePlugin):
        def validate_spec(self, spec, result):
            result["errors"].append({
                "type": "plugin_error",
                "message": "Plugin validation error",
            })
            result["warnings"].append({
                "type": "plugin_warning",
                "message": "Plugin validation warning",
            })

    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
        plugins=[TestPlugin()],
    )

    spec.path(
        path="/users",
        operations={
            "get": {
                "responses": {
                    "200": {
                        "description": "A list of users",
                    },
                },
            },
        },
    )

    result = spec.validate()
    assert len(result["errors"]) == 1
    assert result["errors"][0]["type"] == "plugin_error"
    assert len(result["warnings"]) == 1
    assert result["warnings"][0]["type"] == "plugin_warning"


def test_validate_path_parameters_with_ref():
    """Test path parameters validation with $ref references."""
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    # Register a path parameter component
    spec.components.parameter("user_id", "path", {
        "schema": {
            "type": "integer",
        },
    })

    # Test path with $ref to path parameter in operation
    spec.path(
        path="/users/{user_id}",
        operations={
            "get": {
                "parameters": [
                    {
                        "$ref": "#/components/parameters/user_id",
                    },
                ],
                "responses": {
                    "200": {
                        "description": "A user",
                    },
                },
            },
        },
    )

    result = spec.validate()
    assert len(result["errors"]) == 0


def test_validate_global_refs():
    """Test global $ref validation."""
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    # Register a schema component
    spec.components.schema("User", {
        "type": "object",
        "properties": {
            "id": {
                "type": "integer",
            },
            "name": {
                "type": "string",
            },
        },
    })

    # Test global $ref in components
    spec.components.response("UserResponse", {
        "description": "A user",
        "content": {
            "application/json": {
                "schema": {
                    "$ref": "#/components/schemas/User",
                },
            },
        },
    })

    result = spec.validate()
    assert len(result["errors"]) == 0


def test_validate_lazy_components():
    """Test validation of lazy registered components."""
    spec = APISpec(
        title="Test API",
        version="1.0.0",
        openapi_version="3.0.2",
    )

    # Register a schema lazily
    spec.components.schema("User", {
        "type": "object",
        "properties": {
            "id": {
                "type": "integer",
            },
            "name": {
                "type": "string",
            },
        },
    }, lazy=True)

    # Test referencing the lazy schema
    spec.path(
        path="/users",
        operations={
            "get": {
                "responses": {
                    "200": {
                        "description": "A list of users",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "array",
                                    "items": {
                                        "$ref": "#/components/schemas/User",
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    )

    result = spec.validate()
    assert len(result["errors"]) == 0
