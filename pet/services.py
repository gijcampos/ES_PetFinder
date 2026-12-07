import math
from datetime import date
from .models import HistoricoLocalizacao, PetTutor
from endereco.models import Endereco
from django.utils import timezone
import logging
from decimal import Decimal, InvalidOperation
from notificacao.services import processar_monitoramento_pet

logger = logging.getLogger(__name__)

RAIO_SEGURO_PADRAO_METROS = 100


def calcular_distancia_metros(lat1, lon1, lat2, lon2) -> int:
    """
    Calcula a distância em metros entre duas coordenadas (latitude/longitude)
    utilizando a Fórmula de Haversine.
    """
    raio_terra_metros = 6371000

    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return round(raio_terra_metros * c)


def obter_endereco_base_pet(pet, tutor=None):
    """
    Busca o endereço base (com latitude e longitude cadastradas) do tutor do pet.
    Se o tutor logado não for passado, busca pelo primeiro vínculo em PetTutor.
    """
    if tutor is None:
        vinculo = PetTutor.objects.filter(id_coleira=pet).select_related('id_tutor').first()
        if not vinculo:
            return None
        tutor = vinculo.id_tutor

    return Endereco.objects.filter(
        id_tutor=tutor,
        latitude__isnull=False,
        longitude__isnull=False
    ).first()


def obter_historico_diario(pet, data_consulta: date, tutor=None, raio_seguro_metros: int = RAIO_SEGURO_PADRAO_METROS):
    """
    Busca e processa os registros de localização de um pet em uma data específica,
    comparando com o endereço base do tutor para detectar saídas do raio.
    """
    endereco_base = obter_endereco_base_pet(pet, tutor=tutor)

    registros = HistoricoLocalizacao.objects.filter(
        id_coleira=pet,
        data_hora__date=data_consulta
    )

    linha_do_tempo = []
    total_saidas_raio = 0
    estava_fora = False

    # Texto amigável do endereço de casa (ex: "Rua Guarapuava, Nº 0000")
    texto_casa = "Endereço cadastrado"
    if endereco_base:
        num = endereco_base.numero if endereco_base.numero else "S/N"
        texto_casa = f"{endereco_base.logradouro}, Nº {num}"

    for reg in registros:
        fora_do_raio = False
        distancia = None

        if endereco_base:
            distancia = calcular_distancia_metros(
                endereco_base.latitude,
                endereco_base.longitude,
                reg.latitude,
                reg.longitude
            )
            fora_do_raio = distancia > raio_seguro_metros

        # Define título e subtítulo conforme o protótipo (HU008)
        if fora_do_raio:
            total_saidas_raio += 1
            titulo = "SAÍDA DO RAIO"
            subtitulo = f"Fora do raio seguro • {distancia} m de casa"
        elif estava_fora and not fora_do_raio:
            titulo = "Voltou ao raio seguro"
            subtitulo = f"Dentro do raio | {texto_casa}"
        else:
            titulo = "Em casa"
            subtitulo = f"Dentro do raio | {texto_casa}"

        estava_fora = fora_do_raio

        linha_do_tempo.append({
            "id": reg.id_localizacao,
            "horario": timezone.localtime(reg.data_hora).strftime("%H:%M"),
            "latitude": float(reg.latitude),
            "longitude": float(reg.longitude),
            "distancia_metros": distancia,
            "fora_do_raio": fora_do_raio,
            "titulo": titulo,
            "subtitulo": subtitulo,
        })

    return {
        "registros": linha_do_tempo,
        "total_registros": len(linha_do_tempo),
        "total_saidas_raio": total_saidas_raio,
        "centro_mapa": {
            "latitude": float(endereco_base.latitude) if endereco_base else None,
            "longitude": float(endereco_base.longitude) if endereco_base else None,
            "raio_metros": raio_seguro_metros,
        }
    }

def obter_status_tempo_real_pet(pet, tutor=None, raio_seguro_metros: int = 10):
    endereco_base = obter_endereco_base_pet(pet, tutor=tutor)
    ultima_loc = HistoricoLocalizacao.objects.filter(id_coleira=pet).order_by('-data_hora').first()

    endereco_info = None
    if endereco_base:
        num = endereco_base.numero if endereco_base.numero else "S/N"
        endereco_info = {
            "latitude": float(endereco_base.latitude),
            "longitude": float(endereco_base.longitude),
            "raio_metros": raio_seguro_metros,
            "texto": f"{endereco_base.logradouro}, {num} - {endereco_base.bairro}, {endereco_base.cidade} - {endereco_base.estado}",
        }

    if not ultima_loc:
        return {
            "id_coleira": pet.id_coleira,
            "nome": pet.nome,
            "tem_localizacao": False,
            "ao_vivo": False,
            "endereco": endereco_info,
        }

    agora = timezone.now()
    segundos_atras = max(0, int((agora - ultima_loc.data_hora).total_seconds()))
    # Considera "Ao vivo" se enviou sinal nos últimos 5 minutos (300s)
    ao_vivo = segundos_atras <= 300

    distancia = None
    dentro_raio = None
    if endereco_base:
        distancia = calcular_distancia_metros(
            endereco_base.latitude,
            endereco_base.longitude,
            ultima_loc.latitude,
            ultima_loc.longitude,
        )
        dentro_raio = distancia <= raio_seguro_metros

    return {
        "id_coleira": pet.id_coleira,
        "nome": pet.nome,
        "tem_localizacao": True,
        "ao_vivo": ao_vivo,
        "segundos_atras": segundos_atras,
        "ultima_atualizacao": timezone.localtime(ultima_loc.data_hora).strftime("%d/%m/%Y às %H:%M"),
        "latitude": float(ultima_loc.latitude),
        "longitude": float(ultima_loc.longitude),
        "distancia_metros": distancia,
        "dentro_raio": dentro_raio,
        "endereco": endereco_info,
    }
class LocalizacaoInvalida(ValueError):
    """Latitude ou longitude ausente, não numérica ou fora do intervalo."""


def _coordenada(valor, limite, nome):
    try:
        numero = Decimal(str(valor).strip().replace(',', '.'))
    except (InvalidOperation, ValueError):
        raise LocalizacaoInvalida(f'{nome} inválida.')
    if not numero.is_finite() or abs(numero) > limite:
        raise LocalizacaoInvalida(f'{nome} fora do intervalo permitido.')
    return numero.quantize(Decimal('0.000001'))  # a coluna guarda 6 casas decimais


def registrar_localizacao(pet, latitude, longitude, agora=None):
    """Grava a posição do pet e dispara a checagem de alertas (HU007/HU011)."""
    lat = _coordenada(latitude, 90, 'Latitude')
    lon = _coordenada(longitude, 180, 'Longitude')

    registro = HistoricoLocalizacao.objects.create(
        id_coleira=pet,
        data_hora=agora or timezone.now(),
        latitude=lat,
        longitude=lon,
    )
    _verificar_alertas(pet)
    return registro


def _verificar_alertas(pet):
    """Roda o monitoramento para cada tutor do pet que tenha endereço com coordenadas."""
    for vinculo in PetTutor.objects.filter(id_coleira=pet).select_related('id_tutor'):
        tutor = vinculo.id_tutor
        casa = obter_endereco_base_pet(pet, tutor=tutor)
        if not casa:
            continue
        try:
            processar_monitoramento_pet(pet, tutor, float(casa.latitude), float(casa.longitude))
        except Exception:
            # Falha de e-mail etc. não pode perder a localização, que já foi gravada.
            logger.exception('Falha ao processar alertas do pet %s', pet.pk)