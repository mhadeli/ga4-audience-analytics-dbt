{% macro get_event_param(param_name, value_type='string') %}
    {%- if value_type == 'string' -%}
        (SELECT ep.value.string_value FROM UNNEST(event_params) AS ep WHERE ep.key = '{{ param_name }}')
    {%- elif value_type == 'int' -%}
        (SELECT ep.value.int_value FROM UNNEST(event_params) AS ep WHERE ep.key = '{{ param_name }}')
    {%- elif value_type == 'float' -%}
        (SELECT ep.value.float_value FROM UNNEST(event_params) AS ep WHERE ep.key = '{{ param_name }}')
    {%- elif value_type == 'double' -%}
        (SELECT ep.value.double_value FROM UNNEST(event_params) AS ep WHERE ep.key = '{{ param_name }}')
    {%- elif value_type == 'coalesce' -%}
        (
            SELECT
                COALESCE(
                    ep.value.string_value,
                    CAST(ep.value.int_value AS STRING),
                    CAST(ep.value.float_value AS STRING),
                    CAST(ep.value.double_value AS STRING)
                )
            FROM UNNEST(event_params) AS ep
            WHERE ep.key = '{{ param_name }}'
        )
    {%- else -%}
        {{ exceptions.raise_compiler_error("Unsupported value_type '" ~ value_type ~ "' in get_event_param macro.") }}
    {%- endif -%}
{% endmacro %}
