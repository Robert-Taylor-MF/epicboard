from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from .models import Pessoa, Tarefa, Categoria, BossSemanal, SubQuest, Campanha, MissaoEpic, Medalha


# ==========================================
# AUTENTICAÇÃO E SETUP INICIAL
# ==========================================

def setup_conta(request):
    """Wizard de primeiro acesso: criar conta de login."""
    if User.objects.exists():
        return redirect('login')
    
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        senha = request.POST.get('senha', '')
        senha_confirm = request.POST.get('senha_confirm', '')
        
        if not username:
            return render(request, 'setup_conta.html', {'erro': 'Informe um nome de usuário.'})
        if senha != senha_confirm:
            return render(request, 'setup_conta.html', {'erro': 'As senhas não coincidem.'})
        if len(senha) < 4:
            return render(request, 'setup_conta.html', {'erro': 'A senha deve ter pelo menos 4 caracteres.'})
        
        user = User.objects.create_superuser(username=username, password=senha)
        login(request, user)
        return redirect('setup_perfil')
    
    return render(request, 'setup_conta.html')


def setup_perfil(request):
    """Wizard de primeiro acesso: configurar perfil do herói."""
    if not request.user.is_authenticated:
        return redirect('login')
    if Pessoa.objects.filter(is_owner=True).exists():
        return redirect('dashboard')
    
    if request.method == 'POST':
        nome = request.POST.get('nome', '').strip()
        foto = request.FILES.get('foto_perfil')
        
        if not nome:
            return render(request, 'setup_perfil.html', {'erro': 'O herói precisa de um nome!'})
        
        Pessoa.objects.create(
            user=request.user,
            nome=nome,
            foto_perfil=foto,
            is_owner=True,
            level=1,
            xp_atual=0
        )
        return redirect('dashboard')
    
    return render(request, 'setup_perfil.html')


def login_view(request):
    """Tela de login estilizada."""
    if not User.objects.exists():
        return redirect('setup_conta')
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username', '')
        senha = request.POST.get('senha', '')
        user = authenticate(request, username=username, password=senha)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        else:
            return render(request, 'login.html', {'erro': 'Credenciais inválidas. Tente novamente.'})
    
    return render(request, 'login.html')


def logout_view(request):
    """Logout e redireciona para login."""
    logout(request)
    return redirect('login')


def dashboard(request):
    pessoa = Pessoa.objects.filter(is_owner=True).first()
    if not pessoa:
        return redirect('setup_perfil')
        
    categorias = Categoria.objects.all()
    if not categorias:
        Categoria.objects.bulk_create([
            Categoria(nome="Incidente", tipo="INCIDENTE", xp_recompensa_base=15),
            Categoria(nome="Requisição de Serviço", tipo="REQUISICAO", xp_recompensa_base=10),
            Categoria(nome="Problema", tipo="PROBLEMA", xp_recompensa_base=30),
            Categoria(nome="Mudança", tipo="MUDANCA", xp_recompensa_base=50),
            Categoria(nome="Projeto", tipo="PROJETO", xp_recompensa_base=200),
        ])
        categorias = Categoria.objects.all()

    boss = BossSemanal.objects.filter(derrotado=False, data_fim__gte=timezone.now().date()).first()
    if not boss:
        # Se não tem boss da semana, cria um
        boss = BossSemanal.objects.create(
            nome="A Besta da Semana",
            hp_maximo=300, # Precisa de 300 XP numa semana pra vencer
            hp_atual=300,
            data_fim=timezone.now().date() + timezone.timedelta(days=7)
        )

    if request.method == 'POST':
        if 'titulo' in request.POST:
            # Nova Tarefa
            titulo = request.POST.get('titulo')
            categoria_id = request.POST.get('categoria_id')
            prioridade = request.POST.get('prioridade', 'MEDIA')
            
            prazo_str = request.POST.get('prazo')
            prazo = None
            if prazo_str:
                from django.utils.dateparse import parse_datetime
                prazo = parse_datetime(prazo_str)
                
            categoria = get_object_or_404(Categoria, id=categoria_id)
            Tarefa.objects.create(
                titulo=titulo,
                categoria=categoria,
                prioridade=prioridade,
                prazo=prazo,
                responsavel=pessoa
            )
        elif 'concluir_tarefa_id' in request.POST:
            # Concluir Tarefa
            t_id = request.POST.get('concluir_tarefa_id')
            tarefa = get_object_or_404(Tarefa, id=t_id)
            subiu = tarefa.concluir_tarefa()
            if subiu:
                pessoa.refresh_from_db()
                request.session['level_up_data'] = {
                    'level': pessoa.level,
                    'titulo': pessoa.get_titulo(),
                }
        
        return redirect('dashboard')

    tarefas_todas = Tarefa.objects.all().order_by('-data_criacao')
    
    tarefas_todo = tarefas_todas.filter(status='ABERTA')
    tarefas_doing = tarefas_todas.filter(status='ANDAMENTO')
    tarefas_review = tarefas_todas.filter(status='AGUARDANDO')
    tarefas_done = tarefas_todas.filter(status='CONCLUIDA')[:5] # Mostrar só ultimas 5 pra não pesar

    # Epics em Andamento
    epics_ativos = Campanha.objects.filter(status='ATIVA').order_by('-data_criacao')[:4]

    # KPIs Base
    total_abertas = Tarefa.objects.exclude(status='CONCLUIDA').count()
    total_feitas = Tarefa.objects.filter(status='CONCLUIDA').count()
    total_xp_ganho = sum(t.xp_recompensa for t in Tarefa.objects.filter(status='CONCLUIDA'))
    total_sq_feitas = SubQuest.objects.filter(concluida=True).count()
    
    kpi_labels = [c.nome for c in categorias]
    kpi_data = [Tarefa.objects.filter(categoria=c).count() for c in categorias]
    
    # Medalhas do jogador
    medalhas = Medalha.objects.filter(pessoa=pessoa).order_by('data_desbloqueio')
    
    # Level Up data (consome da sessão)
    level_up_data = request.session.pop('level_up_data', None)
    
    context = {
        'pessoa': pessoa,
        'boss': boss,
        'tarefas_todo': tarefas_todo,
        'tarefas_doing': tarefas_doing,
        'tarefas_review': tarefas_review,
        'tarefas_done': tarefas_done,
        'categorias': categorias,
        'epics_ativos': epics_ativos,
        'medalhas': medalhas,
        'level_up_data': level_up_data,
        'kpi': {
            'total_abertas': total_abertas,
            'total_feitas': total_feitas,
            'labels': kpi_labels,
            'data': kpi_data,
            'xp_historico': total_xp_ganho,
            'sq_feitas': total_sq_feitas
        }
    }
    return render(request, 'dashboard.html', context)

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
def update_task_status(request, id):
    if request.method == 'POST':
        tarefa = get_object_or_404(Tarefa, id=id)
        novo_status = request.POST.get('status')
        if novo_status in dict(Tarefa.STATUS_CHOICES).keys():
            if novo_status == 'CONCLUIDA' and tarefa.status != 'CONCLUIDA':
                subiu = tarefa.concluir_tarefa()
                if subiu:
                    tarefa.responsavel.refresh_from_db()
                    request.session['level_up_data'] = {
                        'level': tarefa.responsavel.level,
                        'titulo': tarefa.responsavel.get_titulo(),
                    }
            else:
                tarefa.status = novo_status
                # Limpa data conclusão se for reaberta
                if novo_status != 'CONCLUIDA' and tarefa.data_conclusao:
                    tarefa.data_conclusao = None
                tarefa.save()
            return JsonResponse({'success': True, 'xp_atual': tarefa.responsavel.xp_atual})
    return JsonResponse({'success': False})


def update_perfil(request):
    if request.method == 'POST':
        pessoa = Pessoa.objects.first()
        if pessoa:
            if 'nome' in request.POST:
                pessoa.nome = request.POST.get('nome')
            if 'foto_perfil' in request.FILES:
                pessoa.foto_perfil = request.FILES['foto_perfil']
            if 'cor_tema' in request.POST:
                pessoa.cor_tema = request.POST.get('cor_tema')
            pessoa.save()
    return redirect('dashboard')


def detalhe_tarefa(request, id):
    tarefa = get_object_or_404(Tarefa, id=id)
    categorias = Categoria.objects.all()
    pessoa = Pessoa.objects.first()

    if request.method == 'POST':
        # Handles for the new V3 Features
        if 'add_subquest' in request.POST:
            titulo_sq = request.POST.get('titulo_subquest')
            if titulo_sq:
                SubQuest.objects.create(tarefa=tarefa, titulo=titulo_sq)
            return redirect('detalhe_tarefa', id=tarefa.id)
            
        elif 'toggle_subquest' in request.POST:
            sq_id = request.POST.get('toggle_subquest')
            sq = get_object_or_404(SubQuest, id=sq_id, tarefa=tarefa)
            sq.concluida = not sq.concluida
            sq.save()
            return redirect('detalhe_tarefa', id=tarefa.id)
            
        elif 'remove_subquest' in request.POST:
            sq_id = request.POST.get('remove_subquest')
            sq = get_object_or_404(SubQuest, id=sq_id, tarefa=tarefa)
            sq.delete()
            return redirect('detalhe_tarefa', id=tarefa.id)
            
        elif 'edit_subquest' in request.POST:
            sq_id = request.POST.get('edit_subquest')
            novo_titulo = request.POST.get('titulo_editado')
            sq = get_object_or_404(SubQuest, id=sq_id, tarefa=tarefa)
            if novo_titulo:
                sq.titulo = novo_titulo
                sq.save()
            return redirect('detalhe_tarefa', id=tarefa.id)
            
        elif 'add_tempo' in request.POST:
            minutos = int(request.POST.get('add_tempo', 0))
            if minutos > 0:
                tarefa.tempo_gasto_minutos += minutos
                tarefa.save()
            return redirect('detalhe_tarefa', id=tarefa.id)
            
        # Main form
        tarefa.titulo = request.POST.get('titulo', tarefa.titulo)
        tarefa.descricao = request.POST.get('descricao', tarefa.descricao)
        
        cat_id = request.POST.get('categoria_id')
        if cat_id:
            tarefa.categoria_id = cat_id
            
        prioridade = request.POST.get('prioridade')
        if prioridade in dict(Tarefa.PRIORIDADE_CHOICES).keys():
            tarefa.prioridade = prioridade
            
        if 'prazo' in request.POST:
            prazo_str = request.POST.get('prazo')
            if prazo_str:
                from django.utils.dateparse import parse_datetime
                tarefa.prazo = parse_datetime(prazo_str)
            else:
                tarefa.prazo = None
            
        campanha_id = request.POST.get('campanha_id')
        if campanha_id:
            tarefa.campanha_id = campanha_id
        elif 'campanha_id' in request.POST:
            tarefa.campanha_id = None
            
        status = request.POST.get('status')
        if status in dict(Tarefa.STATUS_CHOICES).keys():
            if status == 'CONCLUIDA' and tarefa.status != 'CONCLUIDA':
                tarefa.concluir_tarefa()
            else:
                tarefa.status = status
                if status != 'CONCLUIDA' and tarefa.data_conclusao:
                    tarefa.data_conclusao = None
                
        tarefa.xp_recompensa = tarefa.categoria.xp_recompensa_base
        tarefa.save()
        return redirect('dashboard')

    campanhas_ativas = Campanha.objects.filter(status='ATIVA')

    context = {
        'tarefa': tarefa,
        'categorias': categorias,
        'pessoa': pessoa,
        'campanhas': campanhas_ativas
    }
    return render(request, 'detalhe_tarefa.html', context)

def campanhas(request):
    if request.method == 'POST':
        titulo = request.POST.get('titulo')
        if titulo:
            Campanha.objects.create(titulo=titulo)
        return redirect('campanhas')
        
    todas = Campanha.objects.all().order_by('-data_criacao')
    return render(request, 'campanhas.html', {'campanhas': todas})

def detalhe_campanha(request, id):
    campanha = get_object_or_404(Campanha, id=id)
    if request.method == 'POST':
        if 'nova_missao_titulo' in request.POST:
            MissaoEpic.objects.create(
                campanha=campanha,
                titulo=request.POST.get('nova_missao_titulo')
            )
            return redirect('detalhe_campanha', id=id)
        elif 'concluir_missao_id' in request.POST:
            from .models import MissaoEpic
            m_id = request.POST.get('concluir_missao_id')
            m = get_object_or_404(MissaoEpic, id=m_id, campanha=campanha)
            m.concluida = True
            m.save()
            return redirect('detalhe_campanha', id=id)
            
        campanha.titulo = request.POST.get('titulo', campanha.titulo)
        campanha.descricao = request.POST.get('descricao', campanha.descricao)
        campanha.status = request.POST.get('status', campanha.status)
        campanha.save()
        return redirect('campanhas')
        
    return render(request, 'detalhe_campanha.html', {'campanha': campanha})

def calendario(request):
    tarefas = Tarefa.objects.filter(prazo__isnull=False).exclude(status='CONCLUIDA')
    # Prepara JSON do FullCalendar
    import json
    events = []
    for t in tarefas:
        events.append({
            'title': f"[{t.categoria.nome}] {t.titulo}",
            'start': t.prazo.isoformat(),
            'url': f"/tarefa/{t.id}/",
            'color': '#F59E0B' if t.status == 'ABERTA' else '#10B981'
        })
    return render(request, 'calendario.html', {'events_json': json.dumps(events)})

def indicadores(request):
    import json
    pessoa = Pessoa.objects.first()
    agora = timezone.now()

    prioridades = ['URGENTE', 'ALTA', 'MEDIA', 'BAIXA']
    labels_map = {'URGENTE': 'Urgente', 'ALTA': 'Alta', 'MEDIA': 'Média', 'BAIXA': 'Baixa'}

    chart_concluidas = []
    chart_pendentes = []
    chart_atrasadas = []
    chart_labels = []

    # Detalhe completo para a lista interativa
    detalhe_tarefas = {p: {'concluidas': [], 'pendentes': [], 'atrasadas': []} for p in prioridades}

    for p in prioridades:
        chart_labels.append(labels_map[p])
        tarefas_p = Tarefa.objects.filter(prioridade=p)

        concluidas = tarefas_p.filter(status='CONCLUIDA')
        pendentes = tarefas_p.exclude(status='CONCLUIDA').filter(
            Q(prazo__isnull=True) | Q(prazo__gte=agora)
        )
        atrasadas = tarefas_p.exclude(status='CONCLUIDA').filter(
            prazo__isnull=False, prazo__lt=agora
        )

        chart_concluidas.append(concluidas.count())
        chart_pendentes.append(pendentes.count())
        chart_atrasadas.append(atrasadas.count())

        for t in concluidas:
            detalhe_tarefas[p]['concluidas'].append({
                'id': t.id, 'titulo': t.titulo,
                'status': t.get_status_display(),
                'prazo': t.prazo.strftime('%d/%m/%Y %H:%M') if t.prazo else '—',
                'categoria': t.categoria.nome if t.categoria else '—',
            })
        for t in pendentes:
            detalhe_tarefas[p]['pendentes'].append({
                'id': t.id, 'titulo': t.titulo,
                'status': t.get_status_display(),
                'prazo': t.prazo.strftime('%d/%m/%Y %H:%M') if t.prazo else '—',
                'categoria': t.categoria.nome if t.categoria else '—',
            })
        for t in atrasadas:
            detalhe_tarefas[p]['atrasadas'].append({
                'id': t.id, 'titulo': t.titulo,
                'status': t.get_status_display(),
                'prazo': t.prazo.strftime('%d/%m/%Y %H:%M') if t.prazo else '—',
                'categoria': t.categoria.nome if t.categoria else '—',
            })

    # Resumo geral para os mini-KPIs
    total_tarefas = Tarefa.objects.count()
    total_concluidas = Tarefa.objects.filter(status='CONCLUIDA').count()
    total_atrasadas = Tarefa.objects.exclude(status='CONCLUIDA').filter(prazo__isnull=False, prazo__lt=agora).count()
    total_pendentes = total_tarefas - total_concluidas - total_atrasadas

    # Listas globais para os cards clicáveis
    def serialize_tarefas(qs):
        return [{'id': t.id, 'titulo': t.titulo, 'status': t.get_status_display(),
                 'prioridade': t.get_prioridade_display(),
                 'prazo': t.prazo.strftime('%d/%m/%Y %H:%M') if t.prazo else '—',
                 'categoria': t.categoria.nome if t.categoria else '—'} for t in qs]

    lista_concluidas = serialize_tarefas(Tarefa.objects.filter(status='CONCLUIDA').order_by('-data_conclusao')[:30])
    lista_pendentes = serialize_tarefas(
        Tarefa.objects.exclude(status='CONCLUIDA').filter(Q(prazo__isnull=True) | Q(prazo__gte=agora)).order_by('-data_criacao')
    )
    lista_atrasadas = serialize_tarefas(
        Tarefa.objects.exclude(status='CONCLUIDA').filter(prazo__isnull=False, prazo__lt=agora).order_by('prazo')
    )

    context = {
        'pessoa': pessoa,
        'chart_labels': chart_labels,
        'chart_concluidas': chart_concluidas,
        'chart_pendentes': chart_pendentes,
        'chart_atrasadas': chart_atrasadas,
        'detalhe_json': detalhe_tarefas,
        'prioridades_keys': prioridades,
        'total_tarefas': total_tarefas,
        'total_concluidas': total_concluidas,
        'total_pendentes': total_pendentes,
        'total_atrasadas': total_atrasadas,
        'lista_concluidas': lista_concluidas,
        'lista_pendentes': lista_pendentes,
        'lista_atrasadas': lista_atrasadas,
    }
    return render(request, 'indicadores.html', context)

def relatorio(request):
    # Pergaminho de tarefas concluídas no ultimo mês/semana
    from django.utils import timezone
    hoje = timezone.now()
    inicio_mes = hoje.replace(day=1, hour=0, minute=0, second=0)
    tarefas_mes = Tarefa.objects.filter(status='CONCLUIDA', data_conclusao__gte=inicio_mes).order_by('-data_conclusao')
    
    total_xp = sum(t.xp_recompensa for t in tarefas_mes)
    total_tempo = sum(t.tempo_gasto_minutos for t in tarefas_mes)
    
    return render(request, 'relatorio_print.html', {
        'tarefas': tarefas_mes,
        'total_xp': total_xp,
        'total_tempo': total_tempo,
        'mes': hoje.strftime('%B %Y')
    })


# ==========================================
# SISTEMA DE BACKUP
# ==========================================

import os
from django.conf import settings

@csrf_exempt
def api_backup_manual(request):
    """Dispara um backup manual via AJAX."""
    if request.method == 'POST':
        try:
            import threading
            from .backup_service import gerar_zip_backup
            t = threading.Thread(target=gerar_zip_backup)
            t.daemon = True
            t.start()
            return JsonResponse({'success': True, 'message': 'Backup iniciado!'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    return JsonResponse({'success': False, 'message': 'Método não permitido'}, status=405)


def api_status_backup(request):
    """Lê o arquivo de estado do backup."""
    import json
    status_file = os.path.join(settings.BASE_DIR, 'backups', 'status.json')
    if os.path.exists(status_file):
        try:
            with open(status_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return JsonResponse(data)
        except Exception:
            return JsonResponse({'status': 'none'})
    return JsonResponse({'status': 'none'})


def api_backup_history(request):
    """Retorna o histórico de backups em JSON."""
    from .backup_service import get_backup_history
    return JsonResponse({'history': get_backup_history()})


def download_backup(request, filename):
    """Permite baixar um arquivo de backup específico."""
    from django.http import FileResponse
    backup_path = os.path.join(settings.BASE_DIR, 'backups', filename)
    if os.path.exists(backup_path) and filename.endswith('.zip'):
        return FileResponse(open(backup_path, 'rb'), as_attachment=True, filename=filename)
    return JsonResponse({'error': 'Arquivo não encontrado'}, status=404)
