from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.urls import reverse
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.admin.views.decorators import staff_member_required
import json

from .forms import CustomUserCreationForm, UserProfileForm, CustomAuthenticationForm
from .models import UserProfile, UserAccessLog


def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)

            if user is not None:
                login(request, user)

                # 记录登录日志
                UserAccessLog.objects.create(
                    user=user,
                    action='用户登录',
                    ip_address=get_client_ip(request),
                    user_agent=request.META.get('HTTP_USER_AGENT', '')
                )

                # 更新用户配置文件的最后登录IP
                if hasattr(user, 'profile'):
                    user.profile.last_login_ip = get_client_ip(request)
                    user.profile.save()

                messages.success(request, f"欢迎回来，{username}！")
                return redirect('home')
            else:
                messages.error(request, "登录失败，请检查用户名和密码。")
        else:
            messages.error(request, "登录失败，请检查用户名和密码。")
    else:
        form = CustomAuthenticationForm()

    return render(request, 'user_management/login.html', {'form': form})


def logout_view(request):
    if request.user.is_authenticated:
        # 记录登出日志
        UserAccessLog.objects.create(
            user=request.user,
            action='用户登出',
            ip_address=get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )

    logout(request)
    messages.info(request, "您已成功登出。")
    return redirect('user_login')


def register_view(request):
    if request.method == 'POST':
        user_form = CustomUserCreationForm(request.POST)
        profile_form = UserProfileForm(request.POST)

        if user_form.is_valid() and profile_form.is_valid():
            user = user_form.save()
            profile = profile_form.save(commit=False)
            profile.user = user
            profile.save()

            # 记录用户创建日志
            UserAccessLog.objects.create(
                user=request.user,
                action=f'创建新用户 {user.username}',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )

            messages.success(request, f"用户 {user.username} 已成功创建！")
            return redirect('user_management')
    else:
        user_form = CustomUserCreationForm()
        profile_form = UserProfileForm()

    return render(request, 'user_management/register.html', {
        'user_form': user_form,
        'profile_form': profile_form
    })


@login_required
def profile_view(request):
    user = request.user

    if request.method == 'POST':
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.save()

        if hasattr(user, 'profile'):
            profile = user.profile
            profile.department = request.POST.get('department', profile.department)
            profile.phone = request.POST.get('phone', profile.phone)
            profile.save()

        messages.success(request, "个人资料已更新！")
        return redirect('user_profile')

    return render(request, 'user_management/profile.html', {'user': user})


@staff_member_required
def user_management_view(request):
    users = User.objects.all().select_related('profile')
    return render(request, 'user_management/management.html', {'users': users})


@staff_member_required
@csrf_exempt
def user_action(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            action = data.get('action')
            user_id = data.get('user_id')

            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return JsonResponse({'success': False, 'error': '用户不存在'}, status=404)

            # 记录操作日志
            log_action = f'{action} 用户 {user.username}'

            if action == 'deactivate':
                user.is_active = False
                user.save()
                message = f"用户 {user.username} 已停用"
            elif action == 'activate':
                user.is_active = True
                user.save()
                message = f"用户 {user.username} 已启用"
            elif action == 'delete':
                username = user.username
                user.delete()
                message = f"用户 {username} 已删除"
            elif action == 'set_admin':
                user.is_staff = True
                user.save()
                message = f"用户 {user.username} 已设置为管理员"
            elif action == 'remove_admin':
                user.is_staff = False
                user.save()
                message = f"用户 {user.username} 已移除管理员权限"
            else:
                return JsonResponse({'success': False, 'error': '无效的操作'}, status=400)

            # 记录操作日志
            UserAccessLog.objects.create(
                user=request.user,
                action=log_action,
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )

            return JsonResponse({'success': True, 'message': message})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)

    return JsonResponse({'success': False, 'error': '仅允许POST请求'}, status=405)


@login_required
def access_logs_view(request):
    # 管理员可以查看所有日志，普通用户只能查看自己的日志
    if request.user.is_staff:
        logs = UserAccessLog.objects.all().order_by('-timestamp')
    else:
        logs = UserAccessLog.objects.filter(user=request.user).order_by('-timestamp')

    return render(request, 'user_management/access_logs.html', {'logs': logs})
