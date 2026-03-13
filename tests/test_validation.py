"""Tests for spec validation functionality."""

import pytest

from apispec import APISpec, BasePlugin
from apispec.exceptions import OpenAPIError
from apispec.validation import (
    ValidationResult,
    ValidationError,
    ValidationWarning,
    validate_spec,
    extract_path_params,
    get_declared_path_params,
)


class TestValidationResult:
    """Tests for ValidationResult class."""

    def test_empty_result_is_valid(self):
        result = ValidationResult()
        assert result.valid is True
        assert result.errors == []
        assert result.warnings == []

    def test_result_with_errors_is_invalid(self):
        result = ValidationResult()
        result.add_error("Test error")
        assert result.valid is False
        assert len(result.errors) == 1

    def test_result_with_warnings_is_valid(self):
        result = ValidationResult()
        result.add_warning("Test warning")
        assert result.valid is True
        assert len(result.warnings) == 1

    def test_add_error_with_location(self):
        result = ValidationResult()
        result.add_error(
            "Missing parameter",
            path="/users/{id}",
            method="get",
            field="parameters",
        )
        assert len(result.errors) == 1
        error = result.errors[0]
        assert error.message == "Missing parameter"
        assert error.path == "/users/{id}"
        assert error.method == "get"
        assert error.field == "parameters"

    def test_merge_results(self):
        result1 = ValidationResult()
        result1.add_error("Error 1")
        result1.add_warning("Warning 1")

        result2 = ValidationResult()
        result2.add_error("Error 2")
        result2.add_warning("Warning 2")

        result1.merge(result2)

        assert len(result1.errors) == 2
        assert len(result1.warnings) == 2


class TestExtractPathParams:
    """Tests for extract_path_params function."""

    def test_no_params(self):
        assert extract_path_params("/users") == set()

    def test_single_param(self):
        assert extract_path_params("/users/{id}") == {"id"}

    def test_multiple_params(self):
        assert extract_path_params("/users/{user_id}/posts/{post_id}") == {
            "user_id",
            "post_id",
        }

    def test_nested_params(self):
        assert extract_path_params("/orgs/{org_id}/teams/{team_id}/members/{member_id}") == {
            "org_id",
            "team_id",
            "member_id",
        }


class TestGetDeclaredPathParams:
    """Tests for get_declared_path_params function."""

    def test_no_params(self):
        path_item = {}
        assert get_declared_path_params(path_item) == set()

    def test_path_level_params(self):
        path_item = {
            "parameters": [
                {"name": "id", "in": "path"},
                {"name": "name", "in": "query"},
            ]
        }
        assert get_declared_path_params(path_item) == {"id"}

    def test_operation_level_params(self):
        path_item = {
            "get": {
                "parameters": [
                    {"name": "id", "in": "path"},
                ]
            }
        }
        assert get_declared_path_params(path_item, path_item["get"]) == {"id"}

    def test_combined_params(self):
        path_item = {
            "parameters": [
                {"name": "org_id", "in": "path"},
            ],
            "get": {
                "parameters": [
                    {"name": "team_id", "in": "path"},
                ]
            }
        }
        assert get_declared_path_params(path_item, path_item["get"]) == {
            "org_id",
            "team_id",
        }


class TestPathParameterValidation:
    """Tests for path parameter validation."""

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_valid_path_params(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "parameters": [{"name": "id", "in": "path"}],
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        result = spec.validate()
        assert result.valid is True

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_missing_path_param(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        result = spec.validate()
        assert result.valid is False
        assert any("id" in str(e) and "not declared" in str(e) for e in result.errors)

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_extra_path_param(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users",
            operations={
                "get": {
                    "parameters": [{"name": "id", "in": "path"}],
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        result = spec.validate()
        assert result.valid is True
        assert any("id" in str(w) and "not found in path template" in str(w) for w in result.warnings)

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_path_level_param_declaration(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users/{id}",
            parameters=[{"name": "id", "in": "path"}],
            operations={
                "get": {"responses": {"200": {"description": "Success"}}},
                "delete": {"responses": {"200": {"description": "Success"}}},
            },
        )
        result = spec.validate()
        assert result.valid is True


class TestOperationIdValidation:
    """Tests for operationId uniqueness validation."""

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_unique_operation_ids(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users",
            operations={
                "get": {"operationId": "getUsers", "responses": {"200": {"description": "Success"}}},
                "post": {"operationId": "createUser", "responses": {"201": {"description": "Created"}}},
            },
        )
        result = spec.validate()
        assert result.valid is True

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_duplicate_operation_ids(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users",
            operations={
                "get": {"operationId": "getUsers", "responses": {"200": {"description": "Success"}}},
            },
        )
        spec.path(
            "/posts",
            operations={
                "get": {"operationId": "getUsers", "responses": {"200": {"description": "Success"}}},
            },
        )
        result = spec.validate()
        assert result.valid is False
        assert any("Duplicate operationId" in str(e) and "getUsers" in str(e) for e in result.errors)


class TestRefValidation:
    """Tests for $ref resolution validation."""

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_valid_schema_ref(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.schema("Pet", {"type": "object"})
        spec.path(
            "/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "description": "Success",
                            "schema" if openapi_version == "2.0" else "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Pet" if openapi_version >= "3" else "#/definitions/Pet"}
                                }
                            } if openapi_version >= "3" else {"$ref": "#/definitions/Pet"}
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert result.valid is True

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_invalid_schema_ref(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "description": "Success",
                            "schema" if openapi_version == "2.0" else "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/NonExistent" if openapi_version >= "3" else "#/definitions/NonExistent"}
                                }
                            } if openapi_version >= "3" else {"$ref": "#/definitions/NonExistent"}
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert result.valid is False
        assert any("NonExistent" in str(e) and "does not exist" in str(e) for e in result.errors)

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_valid_parameter_ref(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.parameter("id", "path", {"description": "User ID"})
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "parameters": ["id"],
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        result = spec.validate()
        assert result.valid is True

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_valid_response_ref(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.response("NotFound", {"description": "Not found"})
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "parameters": [{"name": "id", "in": "path"}],
                    "responses": {
                        "404": {"$ref": "#/components/responses/NotFound" if openapi_version >= "3" else "#/responses/NotFound"}
                    },
                }
            },
        )
        result = spec.validate()
        assert result.valid is True


class TestOpenAPIVersionFieldValidation:
    """Tests for OpenAPI version-specific field validation."""

    def test_v3_fields_allowed_in_v3(self):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
        )
        spec.path(
            "/users",
            operations={
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"}
                            }
                        }
                    },
                    "responses": {"201": {"description": "Created"}},
                }
            },
        )
        result = spec.validate()
        assert result.valid is True

    def test_request_body_not_allowed_in_v2(self):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            "/users",
            operations={
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"}
                            }
                        }
                    },
                    "responses": {"201": {"description": "Created"}},
                }
            },
        )
        result = spec.validate()
        assert result.valid is False
        assert any("requestBody" in str(e) and "OpenAPI 3.x" in str(e) for e in result.errors)

    def test_content_not_allowed_in_v2(self):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            "/users",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "description": "Success",
                            "content": {
                                "application/json": {
                                    "schema": {"type": "object"}
                                }
                            }
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert result.valid is False
        assert any("content" in str(e) and "OpenAPI 3.x" in str(e) for e in result.errors)

    def test_default_response_code_allowed_in_v2(self):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            "/users",
            operations={
                "get": {
                    "responses": {
                        "default": {"description": "Error"}
                    }
                }
            },
        )
        result = spec.validate()
        assert result.valid is True

    def test_default_response_code_allowed_in_v3(self):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
        )
        spec.path(
            "/users",
            operations={
                "get": {
                    "responses": {
                        "default": {"description": "Error"}
                    }
                }
            },
        )
        result = spec.validate()
        assert result.valid is True


class TestStrictMode:
    """Tests for strict validation mode."""

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_strict_mode_raises_on_error(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        with pytest.raises(OpenAPIError) as exc_info:
            spec.validate(strict=True)
        assert "not declared" in str(exc_info.value)

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_strict_mode_passes_on_valid_spec(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "parameters": [{"name": "id", "in": "path"}],
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        result = spec.validate(strict=True)
        assert result.valid is True


class TestPluginValidationHook:
    """Tests for plugin validation hooks."""

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_plugin_can_add_errors(self, openapi_version):
        class CustomValidationPlugin(BasePlugin):
            def validate_spec(self, spec, result):
                result.add_error("Custom validation error from plugin")

        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
            plugins=[CustomValidationPlugin()],
        )
        spec.path(
            "/users",
            operations={
                "get": {"responses": {"200": {"description": "Success"}}}
            },
        )
        result = spec.validate()
        assert result.valid is False
        assert any("Custom validation error from plugin" in str(e) for e in result.errors)

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_plugin_can_add_warnings(self, openapi_version):
        class CustomValidationPlugin(BasePlugin):
            def validate_spec(self, spec, result):
                result.add_warning("Custom validation warning from plugin")

        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
            plugins=[CustomValidationPlugin()],
        )
        spec.path(
            "/users",
            operations={
                "get": {"responses": {"200": {"description": "Success"}}}
            },
        )
        result = spec.validate()
        assert result.valid is True
        assert any("Custom validation warning from plugin" in str(w) for w in result.warnings)

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_plugin_without_validate_spec_hook(self, openapi_version):
        class BasicPlugin(BasePlugin):
            pass

        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
            plugins=[BasicPlugin()],
        )
        spec.path(
            "/users",
            operations={
                "get": {"responses": {"200": {"description": "Success"}}}
            },
        )
        result = spec.validate()
        assert result.valid is True


class TestLazyComponentRefValidation:
    """Tests for lazy component reference validation."""

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_lazy_schema_ref_valid(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.schema("Pet", {"type": "object"}, lazy=True)
        spec.path(
            "/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "description": "Success",
                            "schema" if openapi_version == "2.0" else "content": {
                                "application/json": {
                                    "schema": "Pet"
                                }
                            } if openapi_version >= "3" else "Pet"
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert result.valid is True


class TestComplexScenarios:
    """Tests for complex validation scenarios."""

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_multiple_errors_reported(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "operationId": "getUser",
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        spec.path(
            "/posts/{post_id}",
            operations={
                "get": {
                    "operationId": "getUser",
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        result = spec.validate()
        assert result.valid is False
        assert len(result.errors) >= 2

    @pytest.mark.parametrize("openapi_version", ("2.0", "3.0.0"))
    def test_validation_error_string_format(self, openapi_version):
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            "/users/{id}",
            operations={
                "get": {
                    "responses": {"200": {"description": "Success"}},
                }
            },
        )
        result = spec.validate()
        error_str = str(result.errors[0])
        assert "id" in error_str
        assert "/users/{id}" in error_str
        assert "get" in error_str
