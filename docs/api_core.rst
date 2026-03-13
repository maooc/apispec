Core API
========

apispec
-------

.. automodule:: apispec
    :members:


apispec.core
------------

.. automodule:: apispec.core
    :members: Components

Validation
~~~~~~~~~~

The :class:`APISpec` class provides a :meth:`validate` method to check the generated
specification for common errors. This is useful for catching issues early in development.

Basic Usage
***********

.. code-block:: python

    from apispec import APISpec

    spec = APISpec(
        title="My API",
        version="1.0.0",
        openapi_version="3.0.0",
    )

    # Add paths, schemas, etc.
    spec.path(
        "/users/{id}",
        operations={
            "get": {
                "parameters": [{"name": "id", "in": "path"}],
                "responses": {"200": {"description": "Success"}},
            }
        },
    )

    # Validate the spec
    result = spec.validate()

    if not result.valid:
        for error in result.errors:
            print(f"Error: {error}")
        for warning in result.warnings:
            print(f"Warning: {warning}")
    else:
        print("Spec is valid!")

Strict Mode
***********

When ``strict=True`` is passed, the :meth:`validate` method raises an :class:`OpenAPIError`
exception if any validation errors are found:

.. code-block:: python

    from apispec import APISpec
    from apispec.exceptions import OpenAPIError

    spec = APISpec(
        title="My API",
        version="1.0.0",
        openapi_version="3.0.0",
    )

    # Add paths...

    try:
        spec.validate(strict=True)
        print("Validation passed!")
    except OpenAPIError as e:
        print(f"Validation failed: {e}")

Validation Checks
*****************

The :meth:`validate` method performs the following checks:

1. **Path Parameter Validation**: Ensures all path template parameters (e.g., ``{id}`` in
   ``/users/{id}``) are declared in either path-level or operation-level parameters.
   Also warns about declared path parameters that don't appear in the path template.

2. **operationId Uniqueness**: Verifies that all ``operationId`` values are unique across
   the entire specification. Reports all locations where duplicates are found.

3. **$ref Resolution**: Checks that all ``$ref`` pointers resolve to existing components.
   This includes schemas, parameters, responses, headers, examples, links, and security
   schemes.

4. **OpenAPI Version Compatibility**: Validates that fields match the OpenAPI version.
   For example, ``requestBody``, ``content``, ``callbacks``, and ``links`` are only
   allowed in OpenAPI 3.x specifications.

Plugin Validation Hooks
***********************

Plugins can add custom validation logic by implementing the ``validate_spec`` method:

.. code-block:: python

    from apispec import APISpec, BasePlugin

    class CustomValidationPlugin(BasePlugin):
        def validate_spec(self, spec, result):
            # Add custom validation logic
            if some_condition:
                result.add_error("Custom validation error")
            if another_condition:
                result.add_warning("Custom validation warning")

    spec = APISpec(
        title="My API",
        version="1.0.0",
        openapi_version="3.0.0",
        plugins=[CustomValidationPlugin()],
    )

    result = spec.validate()

ValidationResult
****************

The :meth:`validate` method returns a :class:`~apispec.validation.ValidationResult` object
with the following attributes:

- ``errors``: List of :class:`~apispec.validation.ValidationError` objects
- ``warnings``: List of :class:`~apispec.validation.ValidationWarning` objects
- ``valid``: Boolean property that is ``True`` if there are no errors

Each error and warning includes:

- ``message``: Description of the issue
- ``path``: The path template where the issue was found (if applicable)
- ``method``: The HTTP method where the issue was found (if applicable)
- ``field``: The field name where the issue was found (if applicable)
- ``location``: Additional location information (if applicable)


apispec.exceptions
------------------

.. automodule:: apispec.exceptions
    :members:

apispec.utils
-------------

.. automodule:: apispec.utils
    :members:
