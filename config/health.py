from django.http import JsonResponse


def health(request):
    """Liveness probe: reports that the process is up. No dependencies checked."""
    return JsonResponse({"status": "ok"})
