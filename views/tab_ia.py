import streamlit as st
import pandas as pd
import os
import xestor_db
from enrutador_ia import clasificar_pregunta
from notificador import enviar_telegram 

def render(ia_activa: bool, provedor_seleccionado: str, registrar_consulta_json, gardar_log_accion):
    st.subheader("🤖 Pregúntalle ao sistema en linguaxe natural")
    if not ia_activa:
        st.warning("⚠️ O buscador intelixente por IA atópase desactivado.")
        return

    pregunta_input = st.text_input(
        "Escribe a túa consulta aquí:", 
        value=st.session_state.get("ia_pregunta", ""),
        placeholder="Ex: Devolveme as 15 empresas con máis cartos...",
        key="input_ia_natural_temp"
    )
    st.session_state["ia_pregunta"] = pregunta_input

    if st.button("🚀 Resolver coa IA", type="primary", key="btn_resolver_ia"):
        if pregunta_input:
            registrar_consulta_json(pregunta_input, provedor_seleccionado)
            gardar_log_accion("ai_consultas", f"Provedor: {provedor_seleccionado} | Pregunta: '{pregunta_input}'")
            
            # 📲 NOTIFICACIÓN DE TELEGRAM
            usr = st.session_state.get("usuario_actual", "Anónimo")
            # enviar_telegram(
            #     f"🤖 <b>Consulta á IA</b> ({provedor_seleccionado}) por <code>{usr}</code>:\n"
            #     f"<i>\"{pregunta_input.strip()}\"</i>"
            # )

            with st.spinner("Analizando intención..."):
                plan = clasificar_pregunta(pregunta_input, provedor=provedor_seleccionado)
                intencion = plan.get("intencion")
                params = plan.get("parametros", {})
                
                df_res = pd.DataFrame()
                contexto_datos = ""
                
                if intencion == "top_licitadores":
                    df_res = xestor_db.obter_top_licitadores(limite=params.get("limite", 10))
                    contexto_datos = df_res.to_string(index=False)
                elif intencion == "buscar_contratos":
                    df_res = xestor_db.buscar_contratos_por_texto(params.get("termo", ""), limite=20)
                    contexto_datos = df_res.to_string(index=False) if not df_res.empty else "Sen resultados."

                prompt_resolucion = f"Es un asistente analítico en contratación pública de Galicia. Pregunta: '{pregunta_input}'. Datos:\n{contexto_datos}"
                try:
                    from google import genai
                    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
                    res_ia = client.models.generate_content(
                        model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"), 
                        contents=prompt_resolucion
                    )
                    st.markdown("### 💡 Resposta da IA:")
                    st.write(res_ia.text)
                except Exception as e:
                    st.error(f"Erro na IA: {e}")

                if not df_res.empty:
                    with st.expander("📊 Ver táboa de datos técnicos empregada"):
                        st.dataframe(df_res, width="stretch", hide_index=True)