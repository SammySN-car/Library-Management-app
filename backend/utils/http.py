from flask import request


def json_body():
    """The request's JSON object, or {} when the body is missing, not JSON, or not an object.

    request.get_json() returns None for a `null` body and a list for `[...]`, and calling .get()
    on either turned a bad request into a 500.
    """
    data=request.get_json(silent=True)
    return data if isinstance(data,dict) else {}
