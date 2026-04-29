from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

class Pessoa(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil', null=True, blank=True)
    nome = models.CharField(max_length=100)
    is_owner = models.BooleanField(default=False)
    
    # RPG Gamification
    level = models.IntegerField(default=1)
    xp_atual = models.IntegerField(default=0)
    foto_perfil = models.ImageField(upload_to='avatares/', blank=True, null=True)
    
    # Boss Combats History
    bosses_derrotados = models.IntegerField(default=0)
    
    # Customization Theme
    COR_CHOICES = [
        ('amber', 'Fogo d\'Ambar'),
        ('blue', 'Mana Ancestral'),
        ('emerald', 'Toxicidade Goblin'),
        ('purple', 'Vazio Cósmico'),
        ('rose', 'Cristal de Sangue')
    ]
    cor_tema = models.CharField(max_length=20, choices=COR_CHOICES, default='amber')
    
    def get_cor_rgb(self):
        mapa = {
            'amber': '245 158 11',
            'blue': '59 130 246',
            'emerald': '16 185 129',
            'purple': '168 85 247',
            'rose': '244 63 94'
        }
        return mapa.get(self.cor_tema, '245 158 11')
    
    def get_titulo(self):
        if self.level <= 5: return "Estagiário de Cobre"
        elif self.level <= 10: return "Analista de Ferro"
        elif self.level <= 20: return "Especialista Jedi"
        elif self.level <= 40: return "Cavaleiro do Código"
        elif self.level <= 60: return "Mestre da Forja"
        elif self.level < 100: return "Arquiteto Ancião"
        else: return "Lenda Viva da TI"

    def xp_para_proximo_level(self):
        return self.level * 150

    def progresso_xp(self):
        teto = self.xp_para_proximo_level()
        if teto == 0: return 100
        pct = (self.xp_atual / teto) * 100
        return min(int(pct), 100)

    def ganhar_xp(self, quantidade):
        self.xp_atual += quantidade
        subiu_de_nivel = False
        
        while self.xp_atual >= self.xp_para_proximo_level():
            self.xp_atual -= self.xp_para_proximo_level()
            self.level += 1
            subiu_de_nivel = True
            
        self.save()
        return subiu_de_nivel

    def get_border_class(self):
        """Retorna classes CSS para a borda dinâmica do avatar baseada no nível."""
        if self.level <= 5:
            return 'avatar-border-copper'
        elif self.level <= 10:
            return 'avatar-border-silver'
        elif self.level <= 20:
            return 'avatar-border-gold'
        elif self.level <= 40:
            return 'avatar-border-emerald'
        elif self.level <= 60:
            return 'avatar-border-diamond'
        else:
            return 'avatar-border-legendary'

    def verificar_medalhas(self):
        """Verifica e desbloqueia medalhas baseadas no progresso atual."""
        medalhas_desbloqueadas = []
        total_quests = Tarefa.objects.filter(responsavel=self, status='CONCLUIDA').count()
        total_urgentes = Tarefa.objects.filter(responsavel=self, status='CONCLUIDA', prioridade='URGENTE').count()
        total_bosses = self.bosses_derrotados
        total_epics_concluidas = Campanha.objects.filter(status='CONCLUIDA').count()
        total_epics_criadas = Campanha.objects.count()
        total_subquests = SubQuest.objects.filter(tarefa__responsavel=self, concluida=True).count()
        total_com_prazo = Tarefa.objects.filter(responsavel=self, prazo__isnull=False).count()
        total_tempo_foco = Tarefa.objects.filter(responsavel=self, status='CONCLUIDA').values_list('tempo_gasto_minutos', flat=True)
        soma_tempo = sum(total_tempo_foco)
        
        # Quests antes do prazo
        from django.db.models import F
        quests_antes_prazo = Tarefa.objects.filter(
            responsavel=self, status='CONCLUIDA',
            prazo__isnull=False, data_conclusao__isnull=False,
            data_conclusao__lt=F('prazo')
        ).count()

        # Definição completa das 18 medalhas
        TODAS_MEDALHAS = [
            # Quests
            {'codigo': 'PRIMEIRO_PASSO', 'nome': 'Primeiro Passo', 'descricao': 'Concluiu sua primeira quest', 'icone': 'ph-footprints', 'cor': '#CD7F32', 'condicao': total_quests >= 1},
            {'codigo': 'APRENDIZ', 'nome': 'Aprendiz', 'descricao': 'Concluiu 5 quests', 'icone': 'ph-student', 'cor': '#C0C0C0', 'condicao': total_quests >= 5},
            {'codigo': 'GUERREIRO', 'nome': 'Guerreiro', 'descricao': 'Concluiu 10 quests', 'icone': 'ph-sword', 'cor': '#4ADE80', 'condicao': total_quests >= 10},
            {'codigo': 'VETERANO', 'nome': 'Veterano', 'descricao': 'Concluiu 25 quests', 'icone': 'ph-shield', 'cor': '#3B82F6', 'condicao': total_quests >= 25},
            {'codigo': 'CENTURIAO', 'nome': 'Centurião', 'descricao': 'Concluiu 50 quests', 'icone': 'ph-medal', 'cor': '#F59E0B', 'condicao': total_quests >= 50},
            {'codigo': 'LENDARIO', 'nome': 'Lendário', 'descricao': 'Concluiu 100 quests', 'icone': 'ph-crown', 'cor': '#A855F7', 'condicao': total_quests >= 100},
            {'codigo': 'HEROI_MITICO', 'nome': 'Herói Mítico', 'descricao': 'Concluiu 200 quests', 'icone': 'ph-star-four', 'cor': '#EF4444', 'condicao': total_quests >= 200},
            # Boss
            {'codigo': 'CACADOR_FERAS', 'nome': 'Caçador de Feras', 'descricao': 'Derrotou 1 boss', 'icone': 'ph-skull', 'cor': '#6B7280', 'condicao': total_bosses >= 1},
            {'codigo': 'MATADOR_DRAGOES', 'nome': 'Matador de Dragões', 'descricao': 'Derrotou 5 bosses', 'icone': 'ph-axe', 'cor': '#F97316', 'condicao': total_bosses >= 5},
            {'codigo': 'DESTRUIDOR_MUNDOS', 'nome': 'Destruidor de Mundos', 'descricao': 'Derrotou 10 bosses', 'icone': 'ph-fire', 'cor': '#DC2626', 'condicao': total_bosses >= 10},
            # Especiais
            {'codigo': 'ESTRATEGISTA', 'nome': 'Estrategista', 'descricao': 'Concluiu 3 Epics', 'icone': 'ph-map-trifold', 'cor': '#14B8A6', 'condicao': total_epics_concluidas >= 3},
            {'codigo': 'RELAMPAGO', 'nome': 'Relâmpago', 'descricao': 'Concluiu 1 quest urgente', 'icone': 'ph-lightning', 'cor': '#FBBF24', 'condicao': total_urgentes >= 1},
            {'codigo': 'INFERNO_URGENTE', 'nome': 'Inferno Urgente', 'descricao': 'Concluiu 10 quests urgentes', 'icone': 'ph-fire', 'cor': '#FF6B35', 'condicao': total_urgentes >= 10},
            {'codigo': 'MESTRE_LISTAS', 'nome': 'Mestre das Listas', 'descricao': 'Concluiu 20 sub-quests', 'icone': 'ph-list-checks', 'cor': '#8B5CF6', 'condicao': total_subquests >= 20},
            {'codigo': 'CRONISTA', 'nome': 'Cronista', 'descricao': 'Definiu prazo em 10 quests', 'icone': 'ph-clock', 'cor': '#06B6D4', 'condicao': total_com_prazo >= 10},
            {'codigo': 'PONTUALIDADE', 'nome': 'Pontualidade Absoluta', 'descricao': '5 quests concluídas antes do prazo', 'icone': 'ph-alarm', 'cor': '#10B981', 'condicao': quests_antes_prazo >= 5},
            {'codigo': 'ARQUITETO', 'nome': 'Arquiteto de Mundos', 'descricao': 'Criou 5 Epics', 'icone': 'ph-castle-turret', 'cor': '#7C3AED', 'condicao': total_epics_criadas >= 5},
            {'codigo': 'FOCO_TOTAL', 'nome': 'Foco Total', 'descricao': 'Acumulou 500 min de tempo em foco', 'icone': 'ph-crosshair', 'cor': '#E11D48', 'condicao': soma_tempo >= 500},
        ]

        for m in TODAS_MEDALHAS:
            if m['condicao']:
                medalha, created = Medalha.objects.get_or_create(
                    pessoa=self, codigo=m['codigo'],
                    defaults={
                        'nome': m['nome'],
                        'descricao': m['descricao'],
                        'icone': m['icone'],
                        'cor': m['cor'],
                    }
                )
                if created:
                    medalhas_desbloqueadas.append(medalha)

        return medalhas_desbloqueadas

    def __str__(self):
        return self.nome

class Categoria(models.Model):
    TIPO_CHOICES = [
        ('INCIDENTE', 'Incidente (Quebra/Reparo)'),
        ('REQUISICAO', 'Requisição de Serviço'),
        ('PROBLEMA', 'Problema (Causa-Raiz)'),
        ('MUDANCA', 'Mudança (Nova Feature)'),
        ('PROJETO', 'Projeto (Épico/Longo)'),
    ]
    
    nome = models.CharField(max_length=50)
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    xp_recompensa_base = models.IntegerField(help_text="XP padrão ganho ao fechar uma tarefa dessa categoria.")

    def __str__(self):
        return f"{self.nome} ({self.get_tipo_display()})"

class BossSemanal(models.Model):
    nome = models.CharField(max_length=100, help_text="Ex: Dragão do Prazos, Sobrecarga de Tickets")
    hp_maximo = models.IntegerField(help_text="A quantidade de XP que precisa ser 'dada em dano' para matar o Boss.")
    hp_atual = models.IntegerField()
    data_inicio = models.DateField(default=timezone.now)
    data_fim = models.DateField()
    derrotado = models.BooleanField(default=False)

    def progresso_hp(self):
        if self.hp_maximo == 0: return 0
        pct = (self.hp_atual / self.hp_maximo) * 100
        return max(int(pct), 0)
        
    def tomar_dano(self, dano):
        self.hp_atual -= dano
        if self.hp_atual <= 0:
            self.hp_atual = 0
            self.derrotado = True
        self.save()

    def __str__(self):
        return f"{self.nome} - HP: {self.hp_atual}/{self.hp_maximo}"

class Campanha(models.Model):
    titulo = models.CharField(max_length=200)
    descricao = models.TextField(blank=True, null=True)
    data_criacao = models.DateTimeField(auto_now_add=True)
    prazo = models.DateTimeField(blank=True, null=True)
    status = models.CharField(
        max_length=20, 
        choices=[('ATIVA', 'Ativa'), ('CONCLUIDA', 'Concluída / Vitória')], 
        default='ATIVA'
    )

    def get_progresso(self):
        missoes = self.missoes.all()
        if not missoes: return 0
        feitas = missoes.filter(concluida=True).count()
        return min(int((feitas / missoes.count()) * 100), 100)

    def __str__(self):
        return f"[Campanha] {self.titulo} ({self.get_progresso()}%)"

class MissaoEpic(models.Model):
    campanha = models.ForeignKey(Campanha, on_delete=models.CASCADE, related_name='missoes')
    titulo = models.CharField(max_length=200)
    concluida = models.BooleanField(default=False)
    data_criacao = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.titulo

class Tarefa(models.Model):
    STATUS_CHOICES = [
        ('ABERTA', 'Aberta'),
        ('ANDAMENTO', 'Em Andamento'),
        ('AGUARDANDO', 'Aguardando'),
        ('CONCLUIDA', 'Concluída'),
    ]

    PRIORIDADE_CHOICES = [
        ('BAIXA', 'Baixa'),
        ('MEDIA', 'Média'),
        ('ALTA', 'Alta'),
        ('URGENTE', 'Urgente / Crítica'),
    ]

    titulo = models.CharField(max_length=200)
    descricao = models.TextField(blank=True, null=True)
    categoria = models.ForeignKey(Categoria, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ABERTA')
    prioridade = models.CharField(max_length=20, choices=PRIORIDADE_CHOICES, default='MEDIA')
    responsavel = models.ForeignKey(Pessoa, on_delete=models.PROTECT, related_name='tarefas')
    
    data_criacao = models.DateTimeField(default=timezone.now)
    data_conclusao = models.DateTimeField(blank=True, null=True)
    prazo = models.DateTimeField(blank=True, null=True)
    tempo_gasto_minutos = models.IntegerField(default=0, help_text="Tempo em foco total na Quest (Pomodoro)")
    
    xp_recompensa = models.IntegerField(default=0, help_text="O XP exato que esta quest dará. Será calculado ao salvar baseado na categoria.")
    
    def save(self, *args, **kwargs):
        # Auto calcular XP baseado na categoria se nulo ou zerado
        if getattr(self, 'xp_recompensa', 0) == 0 and self.categoria:
            self.xp_recompensa = self.categoria.xp_recompensa_base
            
        super(Tarefa, self).save(*args, **kwargs)

    def concluir_tarefa(self):
        if self.status != 'CONCLUIDA':
            self.status = 'CONCLUIDA'
            self.data_conclusao = timezone.now()
            self.save()
            
            # Dar XP ao responsável e capturar se subiu de nível
            subiu = self.responsavel.ganhar_xp(self.xp_recompensa)
            
            # Causar Dano ao Boss Semanal ativo se houver
            boss = BossSemanal.objects.filter(derrotado=False, data_fim__gte=timezone.now().date()).first()
            if boss:
                boss.tomar_dano(self.xp_recompensa)
            
            # Verificar medalhas
            self.responsavel.verificar_medalhas()
            
            return subiu
        return False
                
    def get_progresso_checklist(self):
        subs = self.subquests.all()
        if not subs: return 0
        feitas = subs.filter(concluida=True).count()
        return min(int((feitas / subs.count()) * 100), 100)
        
    @property
    def is_enferrujada(self):
        # Task parada em Aberta/Aguardando por mais de 3 dias é enferrujada
        if self.status in ['CONCLUIDA', 'ANDAMENTO']:
            return False
        delta = timezone.now() - self.data_criacao
        return delta.days >= 3

    def __str__(self):
        return f"[{self.get_status_display()}] {self.titulo}"

class SubQuest(models.Model):
    tarefa = models.ForeignKey(Tarefa, on_delete=models.CASCADE, related_name='subquests')
    titulo = models.CharField(max_length=200)
    concluida = models.BooleanField(default=False)

    def __str__(self):
        return self.titulo

class Medalha(models.Model):
    pessoa = models.ForeignKey(Pessoa, on_delete=models.CASCADE, related_name='medalhas')
    codigo = models.CharField(max_length=50)
    nome = models.CharField(max_length=100)
    descricao = models.CharField(max_length=200)
    icone = models.CharField(max_length=50)
    cor = models.CharField(max_length=20, default='#F59E0B')
    data_desbloqueio = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('pessoa', 'codigo')

    def __str__(self):
        return f"{self.nome} — {self.pessoa.nome}"

