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

.. autoclass:: APISpec
    :members: validate

    **Example usage of validate method:**

    .. code-block:: python

        from apispec import APISpec
        from apispec.plugin import BasePlugin

        class CustomPlugin(BasePlugin):
            def validate_spec(self, spec, result):
                # Add custom validation error
                result['errors'].append({
                    'type': 'custom_error',
                    'message': 'Custom validation error'
                })
                # Add custom warning
                result['warnings'].append({
                    'type': 'custom_warning',
                    'message': 'Custom validation warning'
                })

        spec = APISpec(
            title='Test API',
            version='1.0.0',
            openapi_version='3.0.2',
            plugins=[CustomPlugin()]
        )

        # Add a path with a missing parameter
        spec.path(
            path='/users/{user_id}',
            operations={
                'get': {
                    'responses': {
                        '200': {
                            'description': 'A user'
                        }
                    }
                }
            }
        )

        # Non-strict mode: returns errors and warnings
        result = spec.validate(strict=False)
        print(f'Errors: {result["errors"]}')
        print(f'Warnings: {result["warnings"]}')

        # Strict mode: raises OpenAPIError on validation errors
        try:
            spec.validate(strict=True)
        except Exception as e:
            print(f'Validation error: {e}')

apispec.exceptions
------------------

.. automodule:: apispec.exceptions
    :members:

apispec.utils
-------------

.. automodule:: apispec.utils
    :members:
