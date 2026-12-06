import json
import random
import time
import unicodedata
from difflib import SequenceMatcher
from io import BytesIO
from pathlib import Path

import streamlit as st
from gtts import gTTS


# =========================================================
# CONFIGURACIÓN
# =========================================================

st.set_page_config(
    page_title="FlashCards",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed"
)

RUTA_DATOS = Path(__file__).parent / "flashcards.json"


# =========================================================
# ESTILOS RESPONSIVOS
# =========================================================

st.markdown("""
<style>
    .stApp {
        background-color: #F7F1EF;
        color: #49383A;
    }

    .block-container {
        max-width: 1150px;
        padding: 2rem 2rem 4rem 2rem;
    }

    h1, h2, h3 {
        color: #843B46 !important;
    }

    p, label, span {
        color: #49383A;
    }

    div[data-testid="stTextInput"] input,
    div[data-testid="stTextArea"] textarea,
    div[data-testid="stNumberInput"] input {
        background-color: #FFFBF9;
        border: 1px solid #D9B9B7;
        border-radius: 10px;
        color: #49383A;
    }

    div[data-testid="stSelectbox"] > div {
        background-color: #FFFBF9;
    }

    .stButton > button {
        background-color: #367bbc;
        color: white;
        border: none;
        border-radius: 12px;
        padding: 0.65rem 1rem;
        font-weight: 600;
        min-height: 42px;
        transition: 0.2s;
    }

    .stButton > button:hover {
        background-color: #6cb96c;
        color: white;
        border: none;
    }

    div[data-testid="stTabs"] button {
        color: #622931;
        font-weight: 600;
    }

    .tarjeta {
        background-color: #FFFBF9;
        border: 1px solid #D9B9B7;
        border-radius: 18px;
        padding: 30px;
        margin: 15px 0;
        box-shadow: 0 3px 12px rgba(132, 59, 70, 0.06);
    }

    .tarjeta-pregunta {
        font-size: 1.35rem;
        font-weight: 700;
        color: #843B46;
        text-align: center;
        padding: 20px 5px;
        overflow-wrap: anywhere;
    }

    .respuesta {
        background-color: #EFE5E2;
        padding: 18px;
        border-radius: 12px;
        margin-top: 15px;
        overflow-wrap: anywhere;
    }

    .etiqueta {
        color: #6c78b9;
        font-size: 0.85rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1px;
    }

    .contador {
        text-align: center;
        font-size: 0.95rem;
        color: #B96C75;
        font-weight: 700;
    }

    .temporizador {
        background-color: #EFE5E2;
        border-radius: 12px;
        padding: 12px;
        text-align: center;
        font-size: 1.4rem;
        font-weight: bold;
        color: #843B46;
        margin: 10px 0;
    }

    div[data-testid="stProgress"] > div > div {
        background-color: #B96C75;
    }

    @media (max-width: 768px) {
        .block-container {
            padding: 1rem 0.8rem 3rem 0.8rem;
        }

        h1 {
            font-size: 1.8rem !important;
        }

        h2 {
            font-size: 1.4rem !important;
        }

        .tarjeta {
            padding: 18px;
        }

        .tarjeta-pregunta {
            font-size: 1.1rem;
        }

        .stButton > button {
            width: 100%;
            min-height: 46px;
        }

        div[data-testid="stTabs"] {
            overflow-x: auto;
        }
    }

    @media (max-width: 400px) {
        .block-container {
            padding-left: 0.5rem;
            padding-right: 0.5rem;
        }

        .tarjeta {
            padding: 14px;
        }

        .tarjeta-pregunta {
            font-size: 1rem;
        }
    }
</style>
""", unsafe_allow_html=True)


# =========================================================
# NORMALIZACIÓN Y TIPOS DE PREGUNTA
# =========================================================

def normalizar(texto):
    texto = str(texto).casefold().strip()
    texto = unicodedata.normalize("NFD", texto)

    return "".join(
        caracter
        for caracter in texto
        if unicodedata.category(caracter) != "Mn"
    )


def calcular_similitud(respuesta_usuario, respuesta_correcta):
    """Compara dos respuestas y devuelve un valor entre 0 y 1."""

    usuario = normalizar(respuesta_usuario)
    correcta = normalizar(respuesta_correcta)

    if not usuario or not correcta:
        return 0.0

    signos = ".,;:!?¿¡()[]{}\"'"

    for signo in signos:
        usuario = usuario.replace(signo, "")
        correcta = correcta.replace(signo, "")

    usuario = " ".join(usuario.split())
    correcta = " ".join(correcta.split())

    if not usuario or not correcta:
        return 0.0

    similitud_texto = SequenceMatcher(
        None, usuario, correcta
    ).ratio()

    palabras_usuario = set(usuario.split())
    palabras_correctas = set(correcta.split())

    coincidencias = palabras_usuario & palabras_correctas
    palabras_totales = palabras_usuario | palabras_correctas

    similitud_palabras = (
        len(coincidencias) / len(palabras_totales)
        if palabras_totales else 0
    )

    puntuacion = (
        similitud_texto * 0.7
        + similitud_palabras * 0.3
    )

    return min(puntuacion, 1.0)


def es_opcion_multiple(tarjeta):
    tipo = normalizar(tarjeta.get("tipo", ""))
    opciones = tarjeta.get("opciones", [])

    return (
        "opcion multiple" in tipo
        or (
            isinstance(opciones, list)
            and len(opciones) == 4
        )
    )


def obtener_letra_correcta(tarjeta):
    if not es_opcion_multiple(tarjeta):
        return None

    respuesta = str(tarjeta.get("respuesta", "")).strip()
    letras = ["A", "B", "C", "D"]

    if respuesta.upper() in letras:
        return respuesta.upper()

    opciones = tarjeta.get("opciones", [])

    for letra, opcion in zip(letras, opciones):
        if normalizar(respuesta) == normalizar(opcion):
            return letra

    return None


def obtener_respuesta_correcta(tarjeta):
    if not es_opcion_multiple(tarjeta):
        return str(tarjeta.get("respuesta", ""))

    letra = obtener_letra_correcta(tarjeta)
    opciones = tarjeta.get("opciones", [])

    if letra is None:
        return str(
            tarjeta.get("respuesta", "Respuesta no disponible")
        )

    indice = ["A", "B", "C", "D"].index(letra)

    if indice < len(opciones):
        return f"{letra}. {opciones[indice]}"

    return str(tarjeta.get("respuesta", "Respuesta no disponible"))


# =========================================================
# AUDIO DE LAS RESPUESTAS
# =========================================================

@st.cache_data(show_spinner=False)
def generar_audio(texto, lento=False):
    """
    Genera audio en español.
    gTTS requiere conexión a Internet para convertir el texto.
    """

    audio = BytesIO()

    voz = gTTS(
        text=texto,
        lang="es",
        slow=lento
    )

    voz.write_to_fp(audio)
    audio.seek(0)

    return audio.getvalue()


def mostrar_reproductor_respuesta(tarjeta, indice, contexto):
    respuesta = obtener_respuesta_correcta(tarjeta)

    if not respuesta.strip():
        st.warning("Esta tarjeta todavía no tiene una respuesta.")
        return

    st.markdown("#### 🔊 Escuchar respuesta")

    lento = st.checkbox(
        "🐢 Escuchar más despacio",
        value=False,
        key=f"audio_lento_{contexto}_{tarjeta.get('id', indice)}"
    )

    incluir_explicacion = False
    if tarjeta.get("explicacion", "").strip():
        incluir_explicacion = st.checkbox(
            "Incluir explicación adicional en el audio",
            value=True,
            key=f"audio_explicacion_{contexto}_{tarjeta.get('id', indice)}"
        )

    if st.button(
        "▶️ Escuchar respuesta",
        use_container_width=True,
        key=f"reproducir_audio_{contexto}_{tarjeta.get('id', indice)}"
    ):
        texto_audio = respuesta

        if incluir_explicacion:
            texto_audio += (
                ". Explicación adicional: "
                + tarjeta["explicacion"].strip()
            )

        try:
            with st.spinner("Generando audio..."):
                audio_bytes = generar_audio(texto_audio, lento)

            st.audio(audio_bytes, format="audio/mp3")

        except Exception as error:
            st.error(
                "No se pudo generar el audio. "
                "Comprueba tu conexión a Internet e inténtalo nuevamente."
            )
            st.caption(f"Detalle técnico: {error}")


# =========================================================
# PERSISTENCIA DE DATOS
# =========================================================

def cargar_tarjetas():
    if not RUTA_DATOS.exists():
        return []

    try:
        with open(RUTA_DATOS, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)

        if isinstance(datos, list):
            return datos

        return []

    except (json.JSONDecodeError, OSError):
        st.error(
            "No fue posible leer flashcards.json. "
            "Revisa que el archivo tenga un formato JSON válido."
        )
        return []


def guardar_tarjetas(tarjetas):
    temporal = RUTA_DATOS.with_suffix(".tmp")

    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump(
            tarjetas,
            archivo,
            ensure_ascii=False,
            indent=4
        )

    temporal.replace(RUTA_DATOS)


if "tarjetas" not in st.session_state:
    st.session_state.tarjetas = cargar_tarjetas()


def actualizar_datos():
    guardar_tarjetas(st.session_state.tarjetas)


# =========================================================
# ESTADO DE LA APLICACIÓN
# =========================================================

valores_iniciales = {
    "indice_repaso": 0,
    "repaso_revelado": False,
    "preguntas_evaluacion": [],
    "indice_evaluacion": 0,
    "respuestas_evaluacion": {},
    "evaluacion_finalizada": False,
    "inicio_pregunta": None,
    "duracion_pregunta": 30,
    "umbral_similitud": 0.55,
}

for clave, valor in valores_iniciales.items():
    if clave not in st.session_state:
        st.session_state[clave] = valor


# =========================================================
# ENCABEZADO
# =========================================================

st.title("📚 BIENVENIDO A TU ZONA DE PRÁCTICA PATRÓN")
st.markdown("### Practica y evalúa tus conocimientos con tarjetas de estudio")

total_tarjetas = len(st.session_state.tarjetas)

temas = sorted({
    str(t.get("tema", "General"))
    for t in st.session_state.tarjetas
})

col1, col2 = st.columns(2)

with col1:
    st.metric("Tarjetas creadas", total_tarjetas)

with col2:
    st.metric("Temas disponibles", len(temas))


# =========================================================
# PESTAÑAS
# =========================================================

tab_crear, tab_repasar, tab_evaluar, tab_gestion = st.tabs([
    "➕ Crear tarjetas",
    "📖 Repasar",
    "📝 Evaluación",
    "⚙️ Gestionar"
])


# =========================================================
# CREAR TARJETAS
# =========================================================

with tab_crear:
    st.header("Crear una nueva tarjeta")

    with st.form("formulario_tarjeta", clear_on_submit=True):
        tema = st.text_input(
            "Tema o categoría",
            placeholder="Ej. ISO 14001"
        )

        tipo = st.radio(
            "Tipo de pregunta",
            ["Pregunta abierta", "Opción múltiple"],
            horizontal=True
        )

        pregunta = st.text_area(
            "Pregunta",
            placeholder="Escribe aquí tu pregunta..."
        )

        opciones = []

        if tipo == "Opción múltiple":
            st.markdown("**Opciones de respuesta**")

            col_a, col_b = st.columns(2)

            with col_a:
                opcion_a = st.text_input("Opción A")
                opcion_b = st.text_input("Opción B")

            with col_b:
                opcion_c = st.text_input("Opción C")
                opcion_d = st.text_input("Opción D")

            opciones = [
                opcion_a,
                opcion_b,
                opcion_c,
                opcion_d
            ]

            respuesta = st.selectbox(
                "Respuesta correcta",
                ["A", "B", "C", "D"]
            )

        else:
            respuesta = st.text_area(
                "Respuesta correcta",
                placeholder="Escribe la respuesta..."
            )

        explicacion = st.text_area(
            "Explicación adicional (opcional)"
        )

        guardar = st.form_submit_button(
            "💾 Guardar tarjeta",
            use_container_width=True
        )

        if guardar:
            if not tema.strip():
                st.error("Escribe un tema.")

            elif not pregunta.strip():
                st.error("Escribe una pregunta.")

            elif not str(respuesta).strip():
                st.error("Escribe o selecciona una respuesta.")

            elif (
                tipo == "Opción múltiple"
                and any(not opcion.strip() for opcion in opciones)
            ):
                st.error("Completa las cuatro opciones.")

            elif (
                tipo == "Opción múltiple"
                and len(set(normalizar(o) for o in opciones)) != 4
            ):
                st.error("Las cuatro opciones deben ser diferentes.")

            else:
                nueva_tarjeta = {
                    "id": str(time.time_ns()),
                    "tema": tema.strip(),
                    "tipo": tipo,
                    "pregunta": pregunta.strip(),
                    "respuesta": str(respuesta).strip(),
                    "opciones": (
                        opciones if tipo == "Opción múltiple" else []
                    ),
                    "explicacion": explicacion.strip()
                }

                st.session_state.tarjetas.append(nueva_tarjeta)
                actualizar_datos()
                st.success("¡Tarjeta guardada correctamente!")


# =========================================================
# REPASAR TARJETAS
# =========================================================

with tab_repasar:
    st.header("Modo de repaso")

    if not st.session_state.tarjetas:
        st.info("Todavía no tienes tarjetas. Crea una para comenzar.")

    else:
        temas_disponibles = ["Todos"] + sorted({
            str(t.get("tema", "General"))
            for t in st.session_state.tarjetas
        })

        tema_repaso = st.selectbox(
            "Selecciona un tema",
            temas_disponibles,
            key="tema_repaso"
        )

        tarjetas_repaso = [
            t for t in st.session_state.tarjetas
            if (
                tema_repaso == "Todos"
                or t.get("tema") == tema_repaso
            )
        ]

        if tarjetas_repaso:
            if st.session_state.indice_repaso >= len(tarjetas_repaso):
                st.session_state.indice_repaso = 0

            indice = st.session_state.indice_repaso
            tarjeta = tarjetas_repaso[indice]

            st.markdown(
                f'<div class="contador">Tarjeta {indice + 1} '
                f'de {len(tarjetas_repaso)}</div>',
                unsafe_allow_html=True
            )

            st.progress((indice + 1) / len(tarjetas_repaso))

            st.markdown(
                f"""
                <div class="tarjeta">
                    <div class="etiqueta">
                        {tarjeta.get("tema", "General")}
                    </div>
                    <div class="tarjeta-pregunta">
                        {tarjeta.get("pregunta", "")}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

            if es_opcion_multiple(tarjeta):
                for letra, opcion in zip(
                    ["A", "B", "C", "D"],
                    tarjeta.get("opciones", [])
                ):
                    st.markdown(f"**{letra}.** {opcion}")

            if st.session_state.repaso_revelado:
                respuesta_correcta = obtener_respuesta_correcta(tarjeta)

                st.markdown(
                    f"""
                    <div class="respuesta">
                        <div class="etiqueta">
                            Respuesta correcta
                        </div>
                        <strong>{respuesta_correcta}</strong>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

                if tarjeta.get("explicacion"):
                    st.info(tarjeta["explicacion"])

                mostrar_reproductor_respuesta(
                    tarjeta,
                    indice,
                    "repaso"
                )

            if st.button(
                "👁️ Ocultar respuesta"
                if st.session_state.repaso_revelado
                else "👁️ Revelar respuesta",
                use_container_width=True,
                key="revelar_respuesta"
            ):
                st.session_state.repaso_revelado = (
                    not st.session_state.repaso_revelado
                )
                st.rerun()

            col_anterior, col_siguiente = st.columns(2)

            with col_anterior:
                if st.button("⬅️ Anterior", use_container_width=True):
                    st.session_state.indice_repaso = (
                        indice - 1
                    ) % len(tarjetas_repaso)
                    st.session_state.repaso_revelado = False
                    st.rerun()

            with col_siguiente:
                if st.button("Siguiente ➡️", use_container_width=True):
                    st.session_state.indice_repaso = (
                        indice + 1
                    ) % len(tarjetas_repaso)
                    st.session_state.repaso_revelado = False
                    st.rerun()

        else:
            st.info("No hay tarjetas para este tema.")


# =========================================================
# EVALUACIÓN
# =========================================================

with tab_evaluar:
    st.header("Modo de evaluación")

    if not st.session_state.tarjetas:
        st.info("Necesitas crear tarjetas antes de comenzar.")

    # -----------------------------------------------------
    # CONFIGURACIÓN DE EVALUACIÓN
    # -----------------------------------------------------

    elif not st.session_state.preguntas_evaluacion:
        st.markdown("Configura tu evaluación antes de comenzar.")

        temas_evaluacion = ["Todos"] + sorted({
            str(t.get("tema", "General"))
            for t in st.session_state.tarjetas
        })

        tema_seleccionado = st.selectbox(
            "Tema",
            temas_evaluacion,
            key="tema_evaluacion"
        )

        duracion = st.selectbox(
            "Tiempo por pregunta",
            [15, 30, 45, 60],
            format_func=lambda x: f"{x} segundos"
        )

        mezclar = st.checkbox("Mezclar preguntas", value=True)

        st.markdown("### Calificación de preguntas abiertas")
        umbral_similitud = st.slider(
            "Similitud mínima para considerar correcta",
            min_value=50,
            max_value=100,
            value=55,
            step=5,
            format="%d%%",
            help=(
                "Una respuesta debe alcanzar este porcentaje "
                "de similitud para considerarse correcta."
            )
        )

        if st.button(
            "🚀 Comenzar evaluación",
            use_container_width=True
        ):
            preguntas = [
                t.copy()
                for t in st.session_state.tarjetas
                if (
                    tema_seleccionado == "Todos"
                    or t.get("tema") == tema_seleccionado
                )
            ]

            if not preguntas:
                st.warning("No hay preguntas para este tema.")

            else:
                if mezclar:
                    random.shuffle(preguntas)

                for i in range(len(preguntas)):
                    clave_anterior = f"respuesta_{i}"
                    if clave_anterior in st.session_state:
                        del st.session_state[clave_anterior]

                st.session_state.preguntas_evaluacion = preguntas
                st.session_state.indice_evaluacion = 0
                st.session_state.respuestas_evaluacion = {}
                st.session_state.evaluacion_finalizada = False
                st.session_state.duracion_pregunta = duracion
                st.session_state.umbral_similitud = (
                    umbral_similitud / 100
                )
                st.session_state.inicio_pregunta = time.time()

                st.rerun()

    else:
        preguntas = st.session_state.preguntas_evaluacion

        # -------------------------------------------------
        # RESULTADOS
        # -------------------------------------------------

        if st.session_state.evaluacion_finalizada:
            st.subheader("🎉 Evaluación terminada")

            resultados = st.session_state.respuestas_evaluacion

            aciertos = sum(
                1
                for resultado in resultados.values()
                if resultado.get("correcta") is True
            )

            total = len(preguntas)
            porcentaje = aciertos / total * 100 if total > 0 else 0

            st.metric("Calificación", f"{porcentaje:.1f}%")
            st.metric("Respuestas correctas", f"{aciertos}/{total}")
            st.progress(porcentaje / 100)

            if porcentaje >= 80:
                st.success("¡Excelente trabajo!")
            elif porcentaje >= 60:
                st.warning("Buen esfuerzo. Sigue practicando.")
            else:
                st.info("Sigue repasando. Puedes mejorar.")

            st.divider()
            st.subheader("Revisión de respuestas")

            for i, tarjeta in enumerate(preguntas):
                resultado = resultados.get(
                    str(i),
                    {
                        "respuesta": "Sin responder",
                        "correcta": False,
                        "similitud": None
                    }
                )

                with st.expander(
                    f"Pregunta {i + 1}: "
                    f"{tarjeta.get('pregunta', '')}"
                ):
                    st.write(
                        "**Tu respuesta:**",
                        resultado.get("respuesta", "Sin responder")
                    )

                    st.write(
                        "**Respuesta correcta:**",
                        obtener_respuesta_correcta(tarjeta)
                    )

                    if resultado.get("correcta") is True:
                        st.success("Respuesta correcta")
                    else:
                        st.error("Respuesta incorrecta")

                    similitud = resultado.get("similitud")

                    if similitud is not None:
                        st.write(
                            f"**Similitud de tu respuesta:** "
                            f"{similitud * 100:.1f}%"
                        )
                        st.progress(similitud)

                        st.caption(
                            f"Umbral requerido: "
                            f"{st.session_state.umbral_similitud * 100:.0f}%"
                        )

                    if tarjeta.get("explicacion"):
                        st.info(tarjeta["explicacion"])

                    mostrar_reproductor_respuesta(
                        tarjeta,
                        i,
                        "resultado"
                    )

            if st.button(
                "🔄 Nueva evaluación",
                use_container_width=True
            ):
                for i in range(len(preguntas)):
                    clave_anterior = f"respuesta_{i}"
                    if clave_anterior in st.session_state:
                        del st.session_state[clave_anterior]

                st.session_state.preguntas_evaluacion = []
                st.session_state.indice_evaluacion = 0
                st.session_state.respuestas_evaluacion = {}
                st.session_state.evaluacion_finalizada = False
                st.session_state.inicio_pregunta = None

                st.rerun()

        # -------------------------------------------------
        # MOSTRAR PREGUNTAS
        # -------------------------------------------------

        else:
            indice = st.session_state.indice_evaluacion
            tarjeta = preguntas[indice]
            duracion = st.session_state.duracion_pregunta

            if st.session_state.inicio_pregunta is None:
                st.session_state.inicio_pregunta = time.time()

            tiempo_transcurrido = (
                time.time() - st.session_state.inicio_pregunta
            )

            restante = max(0, int(duracion - tiempo_transcurrido))

            st.markdown(
                f'<div class="contador">Pregunta {indice + 1} '
                f'de {len(preguntas)}</div>',
                unsafe_allow_html=True
            )

            st.progress((indice + 1) / len(preguntas))

            st.markdown(
                f"""
                <div class="temporizador">
                    ⏱️ {restante} segundos
                </div>
                """,
                unsafe_allow_html=True
            )

            st.markdown(
                f"""
                <div class="tarjeta">
                    <div class="etiqueta">
                        {tarjeta.get('tema', 'General')}
                    </div>
                    <div class="tarjeta-pregunta">
                        {tarjeta.get('pregunta', '')}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

            clave = f"respuesta_{indice}"

            if es_opcion_multiple(tarjeta):
                opciones = tarjeta.get("opciones", [])

                respuesta_usuario = st.radio(
                    "Selecciona tu respuesta:",
                    ["A", "B", "C", "D"],
                    format_func=lambda letra: (
                        f"{letra}. "
                        f"{opciones[ord(letra) - ord('A')]}"
                        if ord(letra) - ord('A') < len(opciones)
                        else letra
                    ),
                    key=clave
                )
            else:
                respuesta_usuario = st.text_area(
                    "Escribe tu respuesta:",
                    placeholder="Escribe aquí lo que recuerdas...",
                    key=clave
                )

            def avanzar_pregunta(respuesta, correcta, similitud=None):
                st.session_state.respuestas_evaluacion[str(indice)] = {
                    "respuesta": respuesta,
                    "correcta": correcta,
                    "similitud": similitud
                }

                if indice + 1 < len(preguntas):
                    st.session_state.indice_evaluacion += 1
                    st.session_state.inicio_pregunta = time.time()
                else:
                    st.session_state.evaluacion_finalizada = True
                    st.session_state.inicio_pregunta = None

                st.rerun()

            if st.button(
                "Siguiente pregunta ➡️",
                use_container_width=True
            ):
                respuesta_usuario = (
                    respuesta_usuario.strip()
                    if isinstance(respuesta_usuario, str)
                    else ""
                )

                if es_opcion_multiple(tarjeta):
                    letra_correcta = obtener_letra_correcta(tarjeta)

                    correcta = (
                        respuesta_usuario == letra_correcta
                        and letra_correcta is not None
                    )

                    avanzar_pregunta(
                        respuesta_usuario or "Sin responder",
                        correcta
                    )

                else:
                    respuesta_correcta = str(
                        tarjeta.get("respuesta", "")
                    )

                    similitud = calcular_similitud(
                        respuesta_usuario,
                        respuesta_correcta
                    )

                    umbral = st.session_state.umbral_similitud
                    correcta = (
                        bool(respuesta_usuario)
                        and similitud >= umbral
                    )

                    avanzar_pregunta(
                        respuesta_usuario or "Sin responder",
                        correcta,
                        similitud
                    )

            # -------------------------------------------------
            # TEMPORIZADOR AUTOMÁTICO
            # -------------------------------------------------

            @st.fragment(run_every="1s")
            def controlar_tiempo():
                if (
                    st.session_state.evaluacion_finalizada
                    or st.session_state.inicio_pregunta is None
                ):
                    return

                tiempo_restante = max(
                    0,
                    int(
                        st.session_state.duracion_pregunta
                        - (
                            time.time()
                            - st.session_state.inicio_pregunta
                        )
                    )
                )

                st.caption(
                    f"Tiempo restante: {tiempo_restante} segundos"
                )

                if tiempo_restante <= 0:
                    st.session_state.respuestas_evaluacion[str(indice)] = {
                        "respuesta": "Tiempo agotado",
                        "correcta": False,
                        "similitud": None
                    }

                    if indice + 1 < len(preguntas):
                        st.session_state.indice_evaluacion += 1
                        st.session_state.inicio_pregunta = time.time()
                    else:
                        st.session_state.evaluacion_finalizada = True
                        st.session_state.inicio_pregunta = None

                    st.rerun()

            controlar_tiempo()

            if st.button(
                "Finalizar evaluación",
                use_container_width=True
            ):
                st.session_state.evaluacion_finalizada = True
                st.session_state.inicio_pregunta = None
                st.rerun()


# =========================================================
# GESTIÓN DE TARJETAS
# =========================================================

with tab_gestion:
    st.header("Administrar tarjetas")

    tarjetas = st.session_state.tarjetas

    if not tarjetas:
        st.info("No tienes tarjetas registradas.")

    else:
        filtro = st.selectbox(
            "Filtrar por tema",
            ["Todos"] + sorted({
                str(t.get("tema", "General"))
                for t in tarjetas
            }),
            key="filtro_gestion"
        )

        tarjetas_filtradas = [
            (i, t)
            for i, t in enumerate(tarjetas)
            if (
                filtro == "Todos"
                or t.get("tema") == filtro
            )
        ]

        st.write(f"Total: {len(tarjetas_filtradas)} tarjetas")

        for indice_original, tarjeta in tarjetas_filtradas:
            with st.expander(
                f"{tarjeta.get('tema', 'General')} — "
                f"{tarjeta.get('pregunta', '')[:80]}"
            ):
                st.write(
                    "**Tipo:**",
                    tarjeta.get("tipo", "Pregunta abierta")
                )

                st.write(
                    "**Pregunta:**",
                    tarjeta.get("pregunta", "")
                )

                if es_opcion_multiple(tarjeta):
                    for letra, opcion in zip(
                        ["A", "B", "C", "D"],
                        tarjeta.get("opciones", [])
                    ):
                        st.write(f"{letra}. {opcion}")

                st.write(
                    "**Respuesta:**",
                    obtener_respuesta_correcta(tarjeta)
                )

                if tarjeta.get("explicacion"):
                    st.write(
                        "**Explicación:**",
                        tarjeta["explicacion"]
                    )

                if st.button(
                    "🗑️ Eliminar tarjeta",
                    key=f"eliminar_{tarjeta.get('id', indice_original)}"
                ):
                    st.session_state.tarjetas.pop(indice_original)
                    actualizar_datos()
                    st.success("Tarjeta eliminada.")
                    st.rerun()


# =========================================================
# PIE DE PÁGINA
# =========================================================

st.divider()

st.markdown(
    """
    <div style='text-align:center;color:#B96C75;'>
        FlashCards · Aprende a tu ritmo ♡
    </div>
    """,
    unsafe_allow_html=True
)
