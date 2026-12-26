"""How DRF answers. Apart from core.api because DRF loads these while it is being imported."""
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.renderers import JSONRenderer


class Json(JSONRenderer):
    charset = "utf-8"


class AlwaysJson(BaseContentNegotiation):
    """Answers JSON whatever the Accept header says, instead of DRF's 406."""

    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type
