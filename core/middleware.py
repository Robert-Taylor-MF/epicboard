from django.shortcuts import redirect
from django.contrib.auth.models import User


class ForjaAuthMiddleware:
    """
    Middleware que garante autenticação em todas as páginas.
    Redireciona para /login/ se não estiver logado.
    Redireciona para /setup/ se não existir nenhum User no banco.
    """
    ROTAS_PUBLICAS = ['/login/', '/setup/', '/setup-perfil/', '/admin/']

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path

        # Permitir rotas públicas, static e media
        is_public = any(path.startswith(r) for r in self.ROTAS_PUBLICAS)
        is_static = path.startswith('/static/') or path.startswith('/media/')

        if is_public or is_static:
            return self.get_response(request)

        # Se não existe nenhum User, redireciona para o setup inicial
        if not User.objects.exists():
            return redirect('setup_conta')

        # Se não está autenticado, redireciona para login
        if not request.user.is_authenticated:
            return redirect('login')

        # Se não existe Pessoa com is_owner, redireciona para setup do perfil
        from core.models import Pessoa
        if not Pessoa.objects.filter(is_owner=True).exists():
            return redirect('setup_perfil')

        return self.get_response(request)
