from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps


def role_required(required_role):
    """
    验证用户是否具有特定角色的装饰器
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('user_login')

            if not hasattr(request.user, 'profile'):
                messages.error(request, "您的账户缺少必要的配置信息。")
                return redirect('home')

            if request.user.profile.role == required_role or request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            else:
                messages.error(request, "您没有权限访问此页面。")
                return redirect('home')

        return _wrapped_view

    return decorator