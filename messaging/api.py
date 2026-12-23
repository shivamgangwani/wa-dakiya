from uuid import UUID, uuid4

from django.http import JsonResponse
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, HttpError, ValidationError
from ninja.security import HttpBearer

from developers.services import APIError, authenticate

from .delivery import lookup_status
from .submission import Submission, submit

api = NinjaAPI(docs_url=None, openapi_url=None)


class Bearer(HttpBearer):
    def authenticate(self, request, token):
        return authenticate(token)


def respond(payload, status):
    request_id = str(uuid4())
    if status >= 400:
        payload["request_id"] = request_id
    return JsonResponse(payload, status=status, headers={"X-Request-ID": request_id})


@api.exception_handler(APIError)
def api_error(request, error):
    response = respond(
        {"code": error.code, "detail": error.detail, "field_errors": {}}, error.status
    )
    if error.status == 401:
        response["WWW-Authenticate"] = "Bearer"
    if error.retry_after:
        response["Retry-After"] = str(error.retry_after)
    return response


@api.exception_handler(AuthenticationError)
def unauthenticated(request, error):
    return api_error(request, APIError(401, "invalid_credentials", "Invalid API key."))


@api.exception_handler(ValidationError)
def invalid_fields(request, error):
    fields = {
        str(item["loc"][2]): "Invalid value."
        for item in error.errors
        if len(item["loc"]) > 2 and item["loc"][2] in Submission.model_fields
    }
    return respond(
        {
            "code": "invalid_payload",
            "detail": "Check the request fields.",
            "field_errors": fields,
        },
        422,
    )


@api.exception_handler(HttpError)
def invalid_request(request, error):
    return api_error(
        request, APIError(error.status_code, "invalid_request", "Invalid request.")
    )


@api.get("/health", auth=None)
def health(request):
    return {"status": "ok"}


@api.post("/messages", auth=Bearer())
def send(request, payload: Submission):
    receipt = submit(
        credential=request.auth,
        key=request.headers.get("Idempotency-Key", ""),
        data=payload,
    )
    return respond(receipt, 202)


@api.get("/messages/{message_id}", auth=Bearer())
def status(request, message_id: UUID):
    return respond(lookup_status(request.auth, message_id), 200)
