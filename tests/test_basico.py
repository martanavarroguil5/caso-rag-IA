"""Pruebas de las partes deterministas (cálculos, extracción, validación). Sin red ni LLM.

    python -m pytest -q
"""
from src.chunk import partir
from src.hechos.agrupacion import compatibles, discrepancias
from src.hechos.extraccion import extraer_cifras, extraer_fechas, frases
from src.orchestrator import canon, numeros
from src.series_engine import ResultadoSerie, calcular, fmt


def serie(unidad, tipo, valores, frecuencia="A"):
    s = {"unidad": unidad, "tipo_magnitud": tipo, "frecuencia": frecuencia}
    obs = [{"periodo": str(a), "anio": a, "valor": v} for a, v in valores]
    return ResultadoSerie(serie=s, ambito={"ambito_id": "X"}, obs=obs)


# ---------------------------------------------------------------- formato y comparación de cifras
def test_fmt_conserva_precision():
    assert fmt(7.6) == "7,6"
    assert fmt(-12.9) == "-12,9"
    assert fmt(22600.0) == "22.600"
    assert fmt(2.05) == "2,05"


def test_canon_formatos():
    assert canon("1.234,5") == 1234.5
    assert canon("1,234.5") == 1234.5
    assert canon("-11,2") == -11.2
    assert canon("2.6") == 2.6
    assert canon("1.234.567") == 1234567


def test_numeros_ignora_citas_y_siglas():
    assert numeros("Subió al 26,1 % [2] según el G20.") == {26.1}


# ---------------------------------------------------------------- cálculos deterministas
def test_crecimiento_compuesto_no_suma_tasas():
    r = serie("% anual", "real", [(1929, 6.5), (1930, -8.5), (1931, -6.4), (1932, -12.9), (1933, -1.2)])
    calcular(r, 1929, 1933)
    texto = " ".join(r.calculos)
    assert "-26,3 %" in texto          # 0.915*0.936*0.871*0.988 - 1
    assert "1930 a 1933" in texto       # compone desde el año siguiente al inicial


def test_tasa_cambio_en_puntos():
    r = serie("% de la población activa", "tasa", [(2008, 11.3), (2013, 26.1), (2015, 22.1)])
    calcular(r, 2008, 2015)
    assert any("+10,8 puntos porcentuales" in c for c in r.calculos)
    assert any("Faltan datos" in a for a in r.avisos)


def test_nivel_variacion_y_tacc():
    r = serie("euros por habitante", "real", [(2000, 100.0), (2010, 121.9)])
    calcular(r, 2000, 2010)
    assert any("21,9 %" in c and "2,00 %" in c for c in r.calculos)


# ---------------------------------------------------------------- troceado
def test_partir_respeta_tamano_y_no_pierde_texto():
    texto = "\n\n".join(f"Párrafo {i}. " + "Frase de relleno. " * 30 for i in range(5))
    frags = partir(texto, 400, 50)
    assert all(len(f) <= 400 for f in frags)
    assert "Párrafo 4." in " ".join(frags)


# ---------------------------------------------------------------- extracción de hechos
def test_fechas_en_es():
    assert extraer_fechas("On 15 August 1971, Nixon closed the gold window.")[0]["iso"] == "1971-08-15"
    assert extraer_fechas("On August 15, 1971, Nixon acted.")[0]["iso"] == "1971-08-15"
    assert extraer_fechas("El 15 de agosto de 1971 Nixon actuó.")[0]["iso"] == "1971-08-15"
    assert extraer_fechas("En septiembre de 1992 la peseta se devaluó.")[0]["iso"] == "1992-09"
    assert extraer_fechas("In the 1970s inflation rose.") == []


def test_cifras():
    c = extraer_cifras("TARP authorized $700 billion in October 2008.", "en")
    assert c[0]["valor"] == 700e9 and c[0]["unidad"] == "moneda:USD"
    c = extraer_cifras("La tasa de paro llegó al 26,1 % en 2013.", "es")
    assert c[0]["valor"] == 26.1 and c[0]["unidad"] == "porcentaje"


def test_frases_protege_abreviaturas():
    assert len(frases("The U.S. Treasury acted in 2008. Markets rallied.")) == 2


def test_discrepancias_fecha_y_cifra():
    def h(fuente, iso, valor=None):
        return {"editor": fuente, "tipo_fuente": "web", "archivo": fuente, "title": fuente,
                "fechas": [{"iso": iso, "precision": "dia" if len(iso) == 10 else "año"}],
                "cifras": [{"valor": valor, "unidad": "porcentaje"}] if valor is not None else []}
    d = discrepancias([h("a", "1971-08-15"), h("b", "1971-08-15"), h("c", "1971-08-16")], 0.05)
    assert d and d[0]["tipo"] == "fecha"
    d = discrepancias([h("a", "1933", 24.9), h("b", "1933", 25.0)], 0.05)
    assert d == []                       # dentro de la tolerancia
    d = discrepancias([h("a", "1933", 25.0), h("b", "1933", 30.0)], 0.05)
    assert d and d[0]["tipo"] == "cifra"


def test_fechas_compatibles():
    assert compatibles("1971", "1971-08-15")
    assert not compatibles("1971-08-15", "1971-08-16")
