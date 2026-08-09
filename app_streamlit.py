import streamlit as st
import pandas as pd
import json
import os
import io
import zipfile
from datetime import datetime
import xestor_db
import logging

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # Se python-dotenv non está instalado (ex: en Windows portátil), ignórao

import streamlit as st
from notificador import enviar_telegram

# 1. NOTIFICACIÓN DE NOVA CONEXIÓN
if "notificado_conexion" not in st.session_state:
    st.session_state["notificado_conexion"] = True
    # enviar_telegram("🌐 <b>Nova conexión:</b> Un usuario acaba de abrir a aplicación.")

# Importación das vistas modulares
from views import tab_ia, tab_ranking, tab_licitador, tab_organismo, tab_incidencias, tab_texto, tab_incidencias_avanzadas

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

xestor_db.obter_db_path()

# NÚMERO DE VERSIÓN E INFORMACIÓN DE CONTACTO
#   3.5.1: erro visual: (0) en organismos en incidencias avanzadas
#   3.5.0: cambios varios e empresa cometa ok
#   3.4.5: incidencias avanzadas
#   3.4.0: windows
VERSION_APP = "v3.5.1"
AUTOR_APP = "Outros / Alexandre Espinosa Menor"
EMAIL_APP = "aemenor@gmail.com"

st.set_page_config(page_title="Explorador de Contratos Menores", page_icon="🏛️", layout="wide")

# ==============================================================================
# ESTADO DE NAVEGACIÓN
# ==============================================================================
if "pestana_activa" not in st.session_state:
    st.session_state["pestana_activa"] = "🔍 Buscador Intelixente (IA)"

if "ia_pregunta" not in st.session_state:
    st.session_state["ia_pregunta"] = ""

# ==============================================================================
# AUTENTICACIÓN
# ==============================================================================
def verificar_autenticacion():
    # 1. Procurar primeiro en st.secrets e se non existe usar os.environ
    disable_value = st.secrets.get("DISABLE_AUTH", os.environ.get("DISABLE_AUTH", "false"))
    
    if str(disable_value).lower() in ["true", "1", "yes"]:
        st.session_state["autenticado"] = True
        return

    if not st.session_state.get("autenticado", False):
        _, col2, _ = st.columns([1, 2, 1])
        with col2:
            st.title("🔒 Acceso Protexido")
            with st.form("form_login"):
                usr = st.text_input("Usuario")
                pwd = st.text_input("Contrasinal", type="password")
                if st.form_submit_button("Entrar", type="primary", use_container_width=True):
                    if usr == os.environ.get("USUARIO_APP", "admin") and pwd == os.environ.get("PASSWORD_APP", "admin123"):
                        st.session_state["autenticado"] = True
                        enviar_telegram(f"✅ <b>Login correcto:</b> O usuario <code>{usr}</code> iniciou sesión.")
                        st.rerun()
                    else:
                        enviar_telegram(f"🚨 <b>Erro de Auth:</b> Intento fallido de acceso co usuario <code>{usr}</code>.")
                        st.error("❌ Credenciais incorrectas.")
        st.stop()

verificar_autenticacion()

# ==============================================================================
# XESTIÓN DE LOGS E HISTORIAL
# ==============================================================================
LOGS_DIR = "logs"
LOG_FILE = "consultas_log.json"

def gardar_log_accion(categoria: str, detalle: str):
    os.makedirs(LOGS_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    with open(os.path.join(LOGS_DIR, f"{categoria}.log"), "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] -> {detalle}\n")

def registrar_consulta_json(pregunta: str, provider: str):
    novo_log = {"data_hora": datetime.now().strftime("%d/%m/%Y %H:%M:%S"), "pregunta": pregunta, "provider": provider}
    logs = []
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                logs = json.load(f)
        except Exception:
            logs = []
    logs.append(novo_log)
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)

def obter_ultimas_consultas(limite: int = 10):
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                logs = json.load(f)
                return logs[-limite:][::-1]
        except Exception:
            return []
    return []

def xerar_zip_logs():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        if os.path.exists(LOGS_DIR):
            for root, _, files in os.walk(LOGS_DIR):
                for file in files:
                    if file != ".gitkeep":
                        path_completo = os.path.join(root, file)
                        zip_file.write(path_completo, arcname=file)
    buffer.seek(0)
    return buffer


# ==============================================================================
# BARRA LATERAL (SIDEBAR)
# ==============================================================================
provedor_env = os.environ.get("PROVEDOR_IA_DEFECTO", "").strip()
ia_activa = bool(provedor_env)

with st.sidebar:
    # 🟢 CAIXA RESUMO DE BASE DOCUMENTAL
    resumo_db = xestor_db.obter_resumo_base_datos()
    cnt_fmt = f"{resumo_db['total_contratos']:,}".replace(",", ".")
    org_fmt = f"{resumo_db['total_entidades']:,}".replace(",", ".")
    lic_fmt = f"{resumo_db['total_licitadores']:,}".replace(",", ".")

    st.markdown("### Base documental")
    st.markdown(f"""
        <div style="background-color: #e6f4ea; padding: 14px; border-radius: 10px; border: 1px solid #ceebd6; color: #137333; font-size: 0.88rem; line-height: 1.6; margin-bottom: 20px;">
            <strong style="color: #0d652d; font-size: 0.95rem;">Sistema preparado</strong><br>
            📄 <strong>{cnt_fmt}</strong> contratos rexistrados<br>
            🏛️ <strong>{org_fmt}</strong> organismos públicos<br>
            🏢 <strong>{lic_fmt}</strong> licitadores / empresas<br>
            📅 Primeiro contrato: <strong>{resumo_db['primeiro_contrato']}</strong><br>
            📅 Último contrato: <strong>{resumo_db['ultimo_contrato']}</strong><br>
            <div style="margin-top: 8px; font-weight: 700; color: #1e8e3e; font-size: 0.82rem;">{VERSION_APP}</div>
            <div style="margin-top: 4px; font-size: 0.80rem; color: #1e8e3e; border-top: 1px solid #ceebd6; padding-top: 4px;">
                👤 {AUTOR_APP}<br>
                ✉️ <a href="mailto:{EMAIL_APP}" style="color: #0d652d; text-decoration: underline;">{EMAIL_APP}</a>
            </div>
        </div>
    """, unsafe_allow_html=True)

    st.header("⚙️ Configuración")

    # 1. Comprobar se a autenticación está desactivada
    disable_val = st.secrets.get("DISABLE_AUTH", os.environ.get("DISABLE_AUTH", "false"))
    auth_desactivada = str(disable_val).lower() in ["true", "1", "yes"]

    # 2. Amosar o botón de pechar sesión SÓ se a autenticación está activa
    if not auth_desactivada:
        if st.button("🚪 Pechar sesión", use_container_width=True):
            st.session_state["autenticado"] = False
            st.rerun()

    # pechar de todo a app en windows
    if st.button("🛑 Pechar e Salir", use_container_width=True):
        st.info("Pechando o servidor de Contratos Menores...")
        import os
        import time
        time.sleep(1)
        os._exit(0)  # Forzar a saída limpa do proceso de Python
        
    st.divider()
    
    if ia_activa:
        provedor_seleccionado = st.selectbox(
            "Provedor de IA activo:",
            [provedor_env, "gemini", "openai", "anthropic", "ollama"],
            index=0,
            disabled=True,
            help="Configurado mediante a variable PROVEDOR_IA_DEFECTO."
        )
    else:
        provedor_seleccionado = "Desactivado"
        st.text_input("Provedor de IA activo:", value="❌ Desactivado", disabled=True)
    
    st.divider()
    st.markdown("### 📜 Historial (Últimas 10)")
    ultimas_consultas = obter_ultimas_consultas(10)

    if ultimas_consultas:
        for idx, item in enumerate(ultimas_consultas, 1):
            titulo_resumo = item['pregunta'][:30] + "..." if len(item['pregunta']) > 30 else item['pregunta']
            with st.expander(f"{idx}. {titulo_resumo}"):
                st.write(f"**Pregunta:** {item['pregunta']}")
                st.write(f"**Data:** {item['data_hora']}")
                st.write(f"**Modelo:** {item['provider']}")
                
                if st.button("🔄 Volver usar", key=f"hist_btn_{idx}_{item['data_hora']}"):
                    st.session_state["ia_pregunta"] = item["pregunta"]
                    st.session_state["pestana_activa"] = "🔍 Buscador Intelixente (IA)"
                    st.rerun()
    else:
        st.info("Aínda non hai consultas rexistradas.")

    st.divider()
    st.markdown("### 🛠️ Administración de Logs")
        
    if os.path.exists(LOGS_DIR):
        st.download_button(
            label="📦 Descargar logs (.zip)",
            data=xerar_zip_logs(),
            file_name=f"logs_contratos_{datetime.now().strftime('%Y%m%d')}.zip",
            mime="application/zip",
            key="btn_descargar_zip_logs",
            use_container_width=True
        )


# ==============================================================================
# PANEL PRINCIPAL E NAVEGACIÓN
# ==============================================================================
st.title("🏛️ Explorador Intelixente de Contratos Menores")

pestanas = [
    "🔍 Buscador Intelixente (IA)", 
    "🏆 Ranking Global", 
    "🏢 Ficha de Licitador", 
    "🏛️ Ficha de Organismo",
    "⚠️ Incidencias e Anomalías",
    "🔬 Auditoría Avanzada",
    "🔎 Buscador de Texto e Importe"
]

if hasattr(st, "segmented_control"):
    pestana_sel = st.segmented_control(
        "Navegación",
        options=pestanas,
        default=st.session_state["pestana_activa"],
        key="nav_segmented",
        label_visibility="collapsed"
    )
elif hasattr(st, "pills"):
    pestana_sel = st.pills(
        "Navegación",
        options=pestanas,
        default=st.session_state["pestana_activa"],
        key="nav_pills",
        label_visibility="collapsed"
    )
else:
    st.markdown("""
        <style>
        div[data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child { display: none; }
        div[data-testid="stRadio"] div[role="radiogroup"] > label {
            background-color: #f1f5f9; padding: 8px 16px; border-radius: 8px; font-weight: 600; margin-right: 4px;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label:hover { background-color: #e2e8f0; }
        </style>
    """, unsafe_allow_html=True)
    pestana_sel = st.radio(
        "Navegación",
        options=pestanas,
        index=pestanas.index(st.session_state["pestana_activa"]),
        horizontal=True,
        label_visibility="collapsed",
        key="nav_radio_fallback"
    )

if pestana_sel and pestana_sel != st.session_state["pestana_activa"]:
    st.session_state["pestana_activa"] = pestana_sel
    st.rerun()

st.divider()

# LAZY ROUTING
pestana_actual = st.session_state["pestana_activa"]

if pestana_actual == "🔍 Buscador Intelixente (IA)":
    tab_ia.render(ia_activa, provedor_seleccionado, registrar_consulta_json, gardar_log_accion)
elif pestana_actual == "🏆 Ranking Global":
    tab_ranking.render()
elif pestana_actual == "🏢 Ficha de Licitador":
    tab_licitador.render()
elif pestana_actual == "🏛️ Ficha de Organismo":
    tab_organismo.render()
elif pestana_actual == "⚠️ Incidencias e Anomalías":
    tab_incidencias.render()
elif pestana_actual == "🔬 Auditoría Avanzada":
    tab_incidencias_avanzadas.render()
elif pestana_actual == "🔎 Buscador de Texto e Importe":
    tab_texto.render()
