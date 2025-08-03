from django.shortcuts import redirect
from django.urls import reverse
from django.contrib.auth.views import redirect_to_login


class LoginRequiredMiddleware:
    """
    拦截器，要求用户在访问除了登录页面以外的页面时必须登录
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated:
            # 不需要登录的URL路径白名单
            allowed_paths = [
                reverse('user_login'),
                reverse('user_register'),
                '/admin/login/',
                '/static/',
            ]

            # 检查当前路径是否在白名单中
            path = request.path_info
            if not any(path.startswith(allowed) for allowed in allowed_paths):
                return redirect_to_login(path, reverse('user_login'))

        response = self.get_response(request)
        return response