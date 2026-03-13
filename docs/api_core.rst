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

apispec.exceptions
------------------

.. automodule:: apispec.exceptions
    :members:

apispec.utils
-------------

.. automodule:: apispec.utils
    :members:

apispec.validation
------------------

.. automodule:: apispec.validation
    :members:


Validating Your Spec
--------------------

After building your API spec, you can validate it to catch common errors before using it:

.. code-block:: python

    from apispec import APISpec
    from apispec.exceptions import OpenAPIError

    spec = APISpec(
        title="My API",
        version="1.0.0",
        openapi_version="3.0.0",
    )

    # Add your paths and components...
    spec.components.schema("Pet", {"type": "object"})
    spec.path(
        path="/pets/{petId}",
        operations={
            "get": {
                "parameters": [{"name": "petId", "in": "path"}],
                "responses": {"200": {"schema": "Pet"}},
            }
        },
    )

    # Validate the spec (non-strict mode)
    result = spec.validate()
    if not result.is_valid:
        print("Validation errors:", result.errors)
    if result.warnings:
        print("Warnings:", result.warnings)

    # Or use strict mode to raise on first error
    try:
        spec.validate(strict=True)
    except OpenAPIError as e:
        print("Validation failed:", e)

**Validation Checks**

The ``validate()`` method performs the following checks:

1. **Path Parameters**: Ensures all path template parameters (e.g., ``{petId}``) are declared in the path or operation parameters, and warns about unused path parameters.

2. **OperationId Uniqueness**: Verifies that ``operationId`` values are globally unique across all operations.

3. **Reference Validation**: Checks that all ``$ref`` references point to existing components (schemas, parameters, responses, headers, examples, links, security schemes), including lazy-registered components.

4. **Version-Specific Fields**: Validates that fields are used correctly for the OpenAPI version:

   - OpenAPI 2.0: Reports errors for ``requestBody``, ``content``, ``callbacks``, and ``links`` fields (these are OpenAPI 3.0+ only).
   - OpenAPI 3.0+: Validates that response codes are valid HTTP status codes or ``default``.

**Plugin Validation**

Plugins can implement the ``validate_spec(spec, result)`` hook to add custom validation:

.. code-block:: python

    from apispec import BasePlugin

    class MyPlugin(BasePlugin):
        def validate_spec(self, spec, result):
            # Add custom errors/warnings
            if "x-custom" not in spec.get("info", {}):
                result.warnings.append("Missing x-custom in info")

Plugins that don't implement this hook are unaffected.
