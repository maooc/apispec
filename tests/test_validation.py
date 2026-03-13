"""Tests for the validation module."""

import pytest

from apispec import APISpec, BasePlugin, ValidationResult
from apispec.exceptions import OpenAPIError


class TestValidationResult:
    """Tests for ValidationResult class."""

    def test_empty_result_is_valid(self):
        result = ValidationResult()
        assert result.is_valid is True
        assert result.errors == []
        assert result.warnings == []

    def test_result_with_errors_is_invalid(self):
        result = ValidationResult(errors=["error1"])
        assert result.is_valid is False

    def test_result_with_warnings_only_is_valid(self):
        result = ValidationResult(warnings=["warning1"])
        assert result.is_valid is True


class TestPathParameterValidation:
    """Tests for path template parameter validation."""

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_missing_path_parameter(self, openapi_version):
        """Test error when path template param is not declared."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={"get": {"responses": {"200": {"description": "OK"}}}},
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "petId" in result.errors[0]
        assert "not declared" in result.errors[0]
        # Check that error includes path and method context
        assert "GET /pets/{petId}" in result.errors[0]

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_missing_path_parameter_multiple_methods(self, openapi_version):
        """Test error when path template param is missing for specific method."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={
                "get": {
                    "parameters": [{"name": "petId", "in": "path"}],
                    "responses": {"200": {"description": "OK"}},
                },
                "post": {
                    # Missing petId parameter for POST
                    "responses": {"201": {"description": "Created"}},
                },
            },
        )
        result = spec.validate()
        # Only POST should have error, GET is valid
        assert len(result.errors) == 1
        assert "POST /pets/{petId}" in result.errors[0]

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_extra_path_parameter_warning(self, openapi_version):
        """Test warning when path param doesn't appear in template."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "parameters": [
                        {"name": "extraId", "in": "path", "required": True}
                    ],
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert len(result.warnings) == 1
        assert "extraId" in result.warnings[0]
        assert "does not appear" in result.warnings[0]
        # Check that warning includes method context
        assert "GET /pets" in result.warnings[0]

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_extra_path_parameter_at_path_level_warning(self, openapi_version):
        """Test warning when path param at path level doesn't appear in template."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": {"description": "OK"}}}},
            parameters=[{"name": "extraId", "in": "path"}],
        )
        result = spec.validate()
        assert len(result.warnings) == 1
        assert "extraId" in result.warnings[0]
        assert "path '/pets'" in result.warnings[0]

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_path_parameter_at_path_level(self, openapi_version):
        """Test path param declared at path level is recognized for all operations."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={
                "get": {"responses": {"200": {"description": "OK"}}},
                "post": {"responses": {"201": {"description": "Created"}}},
            },
            parameters=[{"name": "petId", "in": "path"}],
        )
        result = spec.validate()
        assert result.is_valid
        assert len(result.errors) == 0

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_path_parameter_at_operation_level(self, openapi_version):
        """Test path param declared at operation level is recognized."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={
                "get": {
                    "parameters": [{"name": "petId", "in": "path"}],
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert result.is_valid
        assert len(result.errors) == 0

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_multiple_path_parameters(self, openapi_version):
        """Test validation with multiple path parameters."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/owners/{ownerId}/pets/{petId}",
            operations={
                "get": {
                    "parameters": [
                        {"name": "petId", "in": "path"},
                        {"name": "ownerId", "in": "path"},
                    ],
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_path_param_in_path_level_only(self, openapi_version):
        """Test path param only in path-level params works for all operations."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={
                "get": {"responses": {"200": {"description": "OK"}}},
                "put": {"responses": {"200": {"description": "OK"}}},
            },
            parameters=[{"name": "petId", "in": "path"}],
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_path_param_mixed_path_and_operation_level(self, openapi_version):
        """Test path params split between path and operation level."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/owners/{ownerId}/pets/{petId}",
            operations={
                "get": {
                    "parameters": [{"name": "petId", "in": "path"}],
                    "responses": {"200": {"description": "OK"}},
                }
            },
            parameters=[{"name": "ownerId", "in": "path"}],
        )
        result = spec.validate()
        assert result.is_valid


class TestOperationIdValidation:
    """Tests for operationId uniqueness validation."""

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_duplicate_operation_id(self, openapi_version):
        """Test error when operationId is duplicated."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "operationId": "getPets",
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        spec.path(
            path="/owners",
            operations={
                "get": {
                    "operationId": "getPets",  # Duplicate
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "getPets" in result.errors[0]
        assert "Duplicate operationId" in result.errors[0]
        assert "/pets" in result.errors[0]
        assert "/owners" in result.errors[0]

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_unique_operation_ids(self, openapi_version):
        """Test no error when operationIds are unique."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "operationId": "getPets",
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        spec.path(
            path="/owners",
            operations={
                "get": {
                    "operationId": "getOwners",
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert result.is_valid


class TestRefValidation:
    """Tests for $ref validation."""

    def test_invalid_schema_ref_v2(self):
        """Test error when schema $ref doesn't exist in OpenAPI 2.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {"schema": "NonExistentSchema"}  # Invalid ref
                    }
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "NonExistentSchema" in result.errors[0]

    def test_invalid_schema_ref_v3(self):
        """Test error when schema $ref doesn't exist in OpenAPI 3.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "content": {
                                "application/json": {
                                    "schema": "NonExistentSchema"  # Invalid ref
                                }
                            }
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "NonExistentSchema" in result.errors[0]

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_valid_schema_ref(self, openapi_version):
        """Test no error when schema $ref exists."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.schema("Pet", {"type": "object"})
        spec.path(
            path="/pets",
            operations={
                "get": {"responses": {"200": {"schema": "Pet"}}}  # Valid ref
            },
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_invalid_parameter_ref(self, openapi_version):
        """Test error when parameter $ref doesn't exist."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={
                "get": {
                    "parameters": ["NonExistentParam"],  # Invalid ref
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        # Will have both path param error and ref error
        assert any("NonExistentParam" in err for err in result.errors)

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_valid_parameter_ref(self, openapi_version):
        """Test no error when parameter $ref exists and matches path template."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        # Register parameter with name matching the path template variable
        spec.components.parameter("petId", "path", {"type": "string"})
        spec.path(
            path="/pets/{petId}",
            operations={
                "get": {
                    "parameters": ["petId"],  # Valid ref
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_invalid_response_ref(self, openapi_version):
        """Test error when response $ref doesn't exist."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {"200": "NonExistentResponse"}  # Invalid ref
                }
            },
        )
        result = spec.validate()
        assert any("NonExistentResponse" in err for err in result.errors)

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_valid_response_ref(self, openapi_version):
        """Test no error when response $ref exists."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.response("NotFound", {"description": "Not found"})
        spec.path(
            path="/pets",
            operations={
                "get": {"responses": {"404": "NotFound"}}  # Valid ref
            },
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["3.0.0"])
    def test_invalid_header_ref_v3(self, openapi_version):
        """Test error when header $ref doesn't exist (OpenAPI 3)."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "description": "OK",
                            "headers": {"X-Rate-Limit": "NonExistentHeader"},
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert any("NonExistentHeader" in err for err in result.errors)

    @pytest.mark.parametrize("openapi_version", ["3.0.0"])
    def test_valid_header_ref_v3(self, openapi_version):
        """Test no error when header $ref exists (OpenAPI 3)."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.header("RateLimit", {"schema": {"type": "integer"}})
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "description": "OK",
                            "headers": {"X-Rate-Limit": "RateLimit"},
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["3.0.0"])
    def test_lazy_component_ref(self, openapi_version):
        """Test that lazy registered components are recognized."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.schema("Pet", {"type": "object"}, lazy=True)
        # Reference the lazy schema
        spec.path(
            path="/pets",
            operations={
                "get": {"responses": {"200": {"schema": "Pet"}}}  # Valid ref
            },
        )
        result = spec.validate()
        assert result.is_valid


class TestVersionSpecificValidation:
    """Tests for OpenAPI version-specific field validation."""

    def test_openapi2_request_body_error(self):
        """Test error when requestBody is used in OpenAPI 2.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            path="/pets",
            operations={
                "post": {
                    "requestBody": {  # Not allowed in OpenAPI 2.0
                        "content": {
                            "application/json": {"schema": {"type": "object"}}
                        }
                    },
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "requestBody" in result.errors[0]
        assert "OpenAPI 2.0" in result.errors[0]

    def test_openapi2_content_in_response_error(self):
        """Test error when content is used in response in OpenAPI 2.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "content": {  # Not allowed in OpenAPI 2.0
                                "application/json": {"schema": {"type": "object"}}
                            }
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "content" in result.errors[0]
        assert "OpenAPI 2.0" in result.errors[0]

    def test_openapi2_callbacks_error(self):
        """Test error when callbacks is used in OpenAPI 2.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            path="/pets",
            operations={
                "post": {
                    "callbacks": {  # Not allowed in OpenAPI 2.0
                        "onData": {
                            "/callback": {
                                "post": {"responses": {"200": {"description": "OK"}}}
                            }
                        }
                    },
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "callbacks" in result.errors[0]
        assert "OpenAPI 2.0" in result.errors[0]

    def test_openapi2_links_error(self):
        """Test error when links is used in response in OpenAPI 2.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "200": {
                            "description": "OK",
                            "links": {  # Not allowed in OpenAPI 2.0
                                "getPet": {"operationId": "getPet"}
                            },
                        }
                    }
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "links" in result.errors[0]
        assert "OpenAPI 2.0" in result.errors[0]

    def test_openapi2_content_in_component_response_error(self):
        """Test error when content is used in component response in OpenAPI 2.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        # In OAS2, responses are registered at top level
        spec.components.response(
            "PetResponse",
            {
                "description": "A pet",
                "content": {  # Not allowed in OpenAPI 2.0
                    "application/json": {"schema": {"type": "object"}}
                }
            }
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": "PetResponse"}}},
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "content" in result.errors[0]
        assert "PetResponse" in result.errors[0]
        assert "OpenAPI 2.0" in result.errors[0]

    def test_openapi2_links_in_component_response_error(self):
        """Test error when links is used in component response in OpenAPI 2.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.components.response(
            "PetResponse",
            {
                "description": "A pet",
                "links": {  # Not allowed in OpenAPI 2.0
                    "getOwner": {"operationId": "getOwner"}
                }
            }
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": "PetResponse"}}},
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "links" in result.errors[0]
        assert "PetResponse" in result.errors[0]
        assert "OpenAPI 2.0" in result.errors[0]

    def test_openapi2_multiple_forbidden_fields(self):
        """Test multiple OpenAPI 2.0 forbidden fields are all reported."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="2.0",
        )
        spec.path(
            path="/pets",
            operations={
                "post": {
                    "requestBody": {"content": {"application/json": {"schema": {"type": "object"}}}},
                    "callbacks": {
                        "onData": {"/callback": {"post": {"responses": {"200": {"description": "OK"}}}}}
                    },
                    "responses": {
                        "200": {
                            "description": "OK",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                            "links": {"getPet": {"operationId": "getPet"}}
                        }
                    },
                }
            },
        )
        result = spec.validate()
        # Should have 4 errors: requestBody, callbacks, content, links
        assert len(result.errors) == 4
        error_str = " ".join(result.errors)
        assert "requestBody" in error_str
        assert "callbacks" in error_str
        assert "content" in error_str
        assert "links" in error_str

    def test_openapi3_valid_fields(self):
        """Test no errors when using OpenAPI 3.0 fields correctly."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
        )
        spec.components.schema("Pet", {"type": "object"})
        spec.path(
            path="/pets",
            operations={
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {"schema": "Pet"}
                        }
                    },
                    "responses": {
                        "201": {
                            "description": "Created",
                            "content": {
                                "application/json": {"schema": "Pet"}
                            },
                        }
                    },
                }
            },
        )
        result = spec.validate()
        assert result.is_valid

    def test_openapi3_default_response_code(self):
        """Test that 'default' response code is valid in OpenAPI 3.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "default": {"description": "Default response"}
                    }
                }
            },
        )
        result = spec.validate()
        assert result.is_valid

    def test_openapi3_invalid_response_code(self):
        """Test error for invalid response code in OpenAPI 3.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "invalid": {"description": "Invalid code"}
                    }
                }
            },
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "invalid" in result.errors[0]

    def test_openapi3_unusual_response_code_warning(self):
        """Test warning for unusual HTTP status code in OpenAPI 3.0."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {
                        "999": {"description": "Unusual code"}
                    }
                }
            },
        )
        result = spec.validate()
        assert len(result.warnings) == 1
        assert "999" in result.warnings[0]


class TestStrictMode:
    """Tests for strict validation mode."""

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_strict_mode_raises_on_error(self, openapi_version):
        """Test that strict=True raises OpenAPIError on validation failure."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={"get": {"responses": {"200": {"description": "OK"}}}},
        )
        with pytest.raises(OpenAPIError):
            spec.validate(strict=True)

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_strict_mode_no_error_when_valid(self, openapi_version):
        """Test that strict=True doesn't raise when spec is valid."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets/{petId}",
            operations={
                "get": {
                    "parameters": [{"name": "petId", "in": "path"}],
                    "responses": {"200": {"description": "OK"}},
                }
            },
        )
        # Should not raise
        result = spec.validate(strict=True)
        assert result.is_valid


class TestPluginValidationHook:
    """Tests for plugin validation hook."""

    def test_plugin_validation_hook_called(self):
        """Test that plugin validate_spec hook is called."""
        hook_called = False
        received_result = None

        class ValidationPlugin(BasePlugin):
            def validate_spec(self, spec, result):
                nonlocal hook_called, received_result
                hook_called = True
                received_result = result
                result.errors.append("Custom plugin error")

        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
            plugins=[ValidationPlugin()],
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": {"description": "OK"}}}},
        )
        result = spec.validate()
        assert hook_called
        assert received_result is result
        assert "Custom plugin error" in result.errors

    def test_plugin_without_validation_hook(self):
        """Test that plugins without validate_spec don't cause errors."""
        class SimplePlugin(BasePlugin):
            def path_helper(self, path, operations, **kwargs):
                return path

        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
            plugins=[SimplePlugin()],
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": {"description": "OK"}}}},
        )
        # Should not raise
        result = spec.validate()
        assert result.is_valid

    def test_multiple_plugins_validation(self):
        """Test validation with multiple plugins."""
        errors_from_plugins = []

        class Plugin1(BasePlugin):
            def validate_spec(self, spec, result):
                errors_from_plugins.append("Plugin1")
                result.warnings.append("Warning from Plugin1")

        class Plugin2(BasePlugin):
            def validate_spec(self, spec, result):
                errors_from_plugins.append("Plugin2")
                result.warnings.append("Warning from Plugin2")

        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version="3.0.0",
            plugins=[Plugin1(), Plugin2()],
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": {"description": "OK"}}}},
        )
        result = spec.validate()
        assert "Plugin1" in errors_from_plugins
        assert "Plugin2" in errors_from_plugins
        assert "Warning from Plugin1" in result.warnings
        assert "Warning from Plugin2" in result.warnings


class TestEdgeCases:
    """Tests for edge cases."""

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_empty_spec(self, openapi_version):
        """Test validation of empty spec."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_path_with_extension(self, openapi_version):
        """Test that x- extensions don't cause issues."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.path(
            path="/pets",
            operations={
                "get": {
                    "responses": {"200": {"description": "OK"}},
                    "x-custom": "value",
                },
                "x-path-extension": {"some": "data"},
            },
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_nested_ref_in_schema(self, openapi_version):
        """Test validation of nested $ref in schema properties."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.schema("Owner", {"type": "object"})
        spec.components.schema(
            "Pet",
            {
                "type": "object",
                "properties": {
                    "owner": "Owner",  # Nested ref
                    "name": {"type": "string"},
                },
            },
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": {"schema": "Pet"}}}},
        )
        result = spec.validate()
        assert result.is_valid

    @pytest.mark.parametrize("openapi_version", ["2.0", "3.0.0"])
    def test_nested_ref_invalid(self, openapi_version):
        """Test error for invalid nested $ref in schema."""
        spec = APISpec(
            title="Test API",
            version="1.0.0",
            openapi_version=openapi_version,
        )
        spec.components.schema(
            "Pet",
            {
                "type": "object",
                "properties": {
                    "owner": "NonExistentOwner",  # Invalid nested ref
                },
            },
        )
        spec.path(
            path="/pets",
            operations={"get": {"responses": {"200": {"schema": "Pet"}}}},
        )
        result = spec.validate()
        assert len(result.errors) == 1
        assert "NonExistentOwner" in result.errors[0]
