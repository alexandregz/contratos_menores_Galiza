import streamlit as st
import pandas as pd
import xestor_db

def render():
    st.subheader("🔎 Busca Rápida por Texto (Obxecto, Organismo, Licitador) ou Importe Exacto (€)")
    
    st.caption(
        "💡 **Busca por texto literal:** Usa comiñas dobres (exemplo: `\"Consellería de Educación\"`) para atopar a frase exacta e evitar resultados con palabras soltas.<br>"
        "💡 **Busca por importe:** Podes introducir a cifra en calquera formato ( `15000` , `18150,00` , `14.999,99 €` ). O sistema atopará os contratos por ese valor exacto ao céntimo.",
        unsafe_allow_html=True
    )

    # 1. Recuperar valores do session_state para manter a busca ao cambiar de pestana
    termo_previo = st.session_state.get("fts_termo_busca", "")
    limite_previo = st.session_state.get("fts_limite_resultados", 3000)

    col_input, col_limite = st.columns([3.2, 0.8])
    
    with col_input:
        termo_busca = st.text_input(
            "Escribe palabras clave, frases entrecomiñadas ou un importe en euros:",
            value=termo_previo,
            placeholder='Ex: "Consellería de Educación", 14999,99€, servizos de limpeza, B28324176...',
            key="input_busca_texto_fts"
        )
        
    with col_limite:
        limite_res = st.number_input(
            "Máx. Resultados:",
            min_value=10,
            max_value=200000,
            value=limite_previo,
            step=500,
            key="number_limite_fts"
        )

    # 2. Gardar o estado actual
    st.session_state["fts_termo_busca"] = termo_busca
    st.session_state["fts_limite_resultados"] = int(limite_res)

    # 3. Executar a busca se hai un termo escrito
    if termo_busca.strip():
        df_res = xestor_db.buscar_contratos_por_texto(termo_busca, limite=int(limite_res))
        
        if not df_res.empty:
            st.success(f"Atopáronse {len(df_res):,} contratos.".replace(",", "."))
            
            altura_tabla = min((len(df_res) + 1) * 38 + 15, 750)
            
            # Configuración con 'width="stretch"' e formato sen decimais para o ID
            col_cfg = {}
            if "ID" in df_res.columns:
                col_cfg["ID"] = st.column_config.NumberColumn("ID", format="%d")

            st.dataframe(
                df_res.style.format({
                    "Importe": "{:,.2f} €"
                }),
                column_config=col_cfg,
                width="stretch",
                hide_index=True,
                height=altura_tabla
            )
        else:
            st.warning("Non se atoparon contratos que coincidan cos criterios de busca.")