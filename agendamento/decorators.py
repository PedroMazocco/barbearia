from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def perfil_required(*tipos):
    """
    Restringe a view aos tipos de usuário informados (RF10).

    - visitante  -> redirecionado ao login;
    - perfil não autorizado -> 403 (mesmo acessando a URL diretamente);
    - perfil autorizado sem cadastro de Cliente/Barbeiro -> enviado para completar o cadastro.
    """
    def decorator(view):
        @login_required
        @wraps(view)
        def _wrapped(request, *args, **kwargs):
            if request.user.tipo_usuario not in tipos:
                raise PermissionDenied('Seu perfil não tem acesso a esta funcionalidade.')
            if request.user.perfil is None:
                messages.info(request, 'Complete seu cadastro para continuar.')
                return redirect('cadastrar_perfil')
            return view(request, *args, **kwargs)
        return _wrapped
    return decorator
