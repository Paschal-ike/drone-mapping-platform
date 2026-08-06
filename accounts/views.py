from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.views import LogoutView as DjangoLogoutView
from django.shortcuts import render
from django.utils.decorators import method_decorator

from common.ratelimit import rate_limit


@method_decorator(rate_limit("login", limit=settings.RATE_LIMIT_LOGIN_PER_MIN), name="post")
class LoginView(DjangoLoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


class LogoutView(DjangoLogoutView):
    next_page = "accounts:login"


@login_required
def profile(request):
    return render(request, "accounts/profile.html")
