from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.throttling import ScopedRateThrottle


class ThrottledObtainAuthToken(ObtainAuthToken):
    """Same as DRF's built-in obtain_auth_token, just rate-limited — this is
    the API's login endpoint."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"
