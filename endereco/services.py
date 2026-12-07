import logging
from decimal import Decimal, InvalidOperation
import requests

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_HEADERS = {
    "User-Agent": "PetFinder/1.0 (UTFPR Engenharia de Software)",
    "Accept-Language": "pt-BR",
}
NOMINATIM_TIMEOUT = 5
PRECISAO_COORDENADA = Decimal("0.000001")


class _ErroRedeGeocodificacao(Exception):
    """Sinaliza falha de rede/timeout para interromper consultas subsequentes."""


def _normalizar_coordenada(valor, limite):
    try:
        numero = Decimal(str(valor).strip())
    except (InvalidOperation, ValueError):
        return None
    if not numero.is_finite() or abs(numero) > limite:
        return None
    return numero.quantize(PRECISAO_COORDENADA)


def _consultar_nominatim(params, timeout=NOMINATIM_TIMEOUT):
    parametros = {
        "format": "json",
        "limit": 1,
        "countrycodes": "br",
        **params,
    }
    try:
        resposta = requests.get(
            NOMINATIM_URL,
            params=parametros,
            headers=NOMINATIM_HEADERS,
            timeout=timeout,
        )
        resposta.raise_for_status()
        resultados = resposta.json()
    except requests.RequestException as exc:
        logger.warning("Falha de rede ao geocodificar endereço no Nominatim: %s", exc)
        raise _ErroRedeGeocodificacao from exc
    except ValueError as exc:
        logger.warning("Resposta inválida do Nominatim: %s", exc)
        return None, None

    if not resultados or not isinstance(resultados, list):
        return None, None

    primeiro = resultados[0]
    lat = _normalizar_coordenada(primeiro.get("lat"), 90)
    lon = _normalizar_coordenada(primeiro.get("lon"), 180)
    if lat is None or lon is None:
        return None, None
    return lat, lon


def _montar_consultas(logradouro, numero, bairro, cidade, estado, cep=None):
    consultas = []
    logradouro = (logradouro or "").strip()
    numero = (numero or "").strip()
    bairro = (bairro or "").strip()
    cidade = (cidade or "").strip()
    estado = (estado or "").strip()
    cep_digitos = "".join(c for c in str(cep or "") if c.isdigit())

    tem_numero = bool(numero) and numero.upper() not in {"S/N", "SN"}

    if logradouro and tem_numero and cidade and estado:
        consultas.append({"q": f"{logradouro}, {numero}, {cidade}, {estado}, Brasil"})

    if logradouro and cidade and estado:
        consultas.append({"q": f"{logradouro}, {cidade}, {estado}, Brasil"})

    if len(cep_digitos) == 8:
        cep_fmt = f"{cep_digitos[:5]}-{cep_digitos[5:]}"
        consultas.append({"postalcode": cep_fmt, "country": "Brazil"})

    if bairro and cidade and estado:
        consultas.append({"q": f"{bairro}, {cidade}, {estado}, Brasil"})

    return consultas


def geocodificar_endereco(logradouro, numero, bairro, cidade, estado, cep=None, timeout=NOMINATIM_TIMEOUT):
    """
    Resolve (latitude, longitude) a partir dos dados de um endereço brasileiro
    usando o Nominatim (OpenStreetMap), com fallback progressivo.
    Retorna (None, None) se não encontrar ou em caso de erro de rede.
    """
    consultas = _montar_consultas(logradouro, numero, bairro, cidade, estado, cep=cep)

    for params in consultas:
        try:
            lat, lon = _consultar_nominatim(params, timeout=timeout)
        except _ErroRedeGeocodificacao:
            return None, None
        if lat is not None and lon is not None:
            return lat, lon

    return None, None


def _assinatura_endereco(endereco):
    if not endereco:
        return None
    return (
        (endereco.cep or "").strip(),
        (endereco.logradouro or "").strip(),
        (endereco.numero or "").strip(),
        (endereco.bairro or "").strip(),
        (endereco.cidade or "").strip(),
        (endereco.estado or "").strip(),
    )


def preencher_coordenadas_endereco(endereco, endereco_anterior=None):
    """
    Garante que `endereco.latitude` e `endereco.longitude` sejam preenchidos.
    - Se o formulário já trouxe coordenadas explícitas, mantém.
    - Se o endereço não mudou e já tinha coordenadas anteriores, reaproveita sem chamar a API.
    - Caso contrário, consulta o serviço de geocodificação.
    """
    if endereco.latitude is not None and endereco.longitude is not None:
        return True

    coordenadas_anteriores = (
        (endereco_anterior.latitude, endereco_anterior.longitude)
        if endereco_anterior
        else (None, None)
    )
    mesmo_endereco = (
        endereco_anterior is not None
        and _assinatura_endereco(endereco) == _assinatura_endereco(endereco_anterior)
    )

    if mesmo_endereco and all(c is not None for c in coordenadas_anteriores):
        endereco.latitude, endereco.longitude = coordenadas_anteriores
        return True

    lat, lon = geocodificar_endereco(
        logradouro=endereco.logradouro,
        numero=endereco.numero,
        bairro=endereco.bairro,
        cidade=endereco.cidade,
        estado=endereco.estado,
        cep=endereco.cep,
    )
    if lat is not None and lon is not None:
        endereco.latitude = lat
        endereco.longitude = lon
        return True

    return False
