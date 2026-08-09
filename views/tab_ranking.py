import streamlit as st
import pandas as pd
import xestor_db

def render():
    st.subheader("🏆 Ranking Global de Adxudicatarios")
    
    col_ent, col_obj = st.columns([1, 1])
    
    with col_ent:
        termo_ent = st.text_input(
            "🔍 Busca de organismo (escribe 3 ou máis caracteres):",
            placeholder="Ex: SERGAS, Cultura, Consellería, Turismo...",
            key="input_busca_organismo_tab2"
        )

        termo_ent_limpo = termo_ent.strip() if termo_ent else ""
        termo_ent_valido = termo_ent_limpo if len(termo_ent_limpo) >= 3 else None

        # Cargamos os organismos filtrados ou o listado completo
        df_orgs_select = xestor_db.obter_lista_organismos(limite=2000, termo=termo_ent_valido)
        
        # Total global sen filtrar de entidades
        stats_bd = xestor_db.obter_resumo_base_datos()
        total_entidades_bd = stats_bd.get('total_entidades', 92)

        if termo_ent_valido:
            num_filtrados = len(df_orgs_select) if not df_orgs_select.empty else 0
            texto_todas_entidades = f'Tódalas entidades con "{termo_ent_valido}" ({num_filtrados})'
        else:
            texto_todas_entidades = f"Tódalas entidades ({total_entidades_bd})"

        opcions_entidades = [None]
        mapa_entidades = {None: texto_todas_entidades}
        if not df_orgs_select.empty:
            opcions_entidades.extend(df_orgs_select['id_entidade'].tolist())
            for _, row in df_orgs_select.iterrows():
                mapa_entidades[row['id_entidade']] = row['nome_entidade']

        id_entidade_param = st.selectbox(
            "Entidade / Organismo seleccionado:",
            options=opcions_entidades,
            format_func=lambda x: mapa_entidades.get(x, texto_todas_entidades),
            index=0,
            key=f"select_entidade_tab2_{termo_ent_limpo}"
        )
        
    with col_obj:
        termo_obj = st.text_input(
            "🔍 Busca de obxecto (escribe 3 ou máis caracteres):",
            placeholder="Ex: zala, limpeza, catering, obras...",
            key=f"input_busca_obxecto_tab2_{id_entidade_param}"
        )

        termo_obj_limpo = termo_obj.strip() if termo_obj else ""
        termo_obj_valido = termo_obj_limpo if len(termo_obj_limpo) >= 3 else None

        df_obxectos = xestor_db.obter_lista_obxectos_contrato(
            limite=100, 
            id_entidade=id_entidade_param, 
            termo=termo_obj_valido
        )

        mapa_obxectos = {}
        if not df_obxectos.empty:
            for _, row in df_obxectos.iterrows():
                mapa_obxectos[f"{row['obxecto']} ({row['total']})"] = row['obxecto']
                
        num_obxectos_real = xestor_db.obter_total_obxectos_distintos(
            id_entidade=id_entidade_param, 
            termo=termo_obj_valido
        )

        texto_todos_obxectos = "Tódolos obxectos de contrato"
        if id_entidade_param is not None and id_entidade_param in mapa_entidades:
            nome_ent = mapa_entidades[id_entidade_param]
            texto_todos_obxectos += f" de {nome_ent}"

        if termo_obj_valido:
            texto_todos_obxectos += f' con "{termo_obj_valido}"'

        fmt_num = f"{num_obxectos_real:,}".replace(",", ".")
        texto_todos_obxectos += f" ({fmt_num})"

        opcions_obxectos = [texto_todos_obxectos] + list(mapa_obxectos.keys())
        
        obxecto_sel = st.selectbox(
            "Obxecto do contrato seleccionado:", 
            options=opcions_obxectos, 
            index=0, 
            key=f"select_obxecto_tab2_{id_entidade_param}_{termo_obj_limpo}"
        )
        
    obxecto_param = mapa_obxectos.get(obxecto_sel) if obxecto_sel != texto_todos_obxectos else None
    termo_filtro_param = termo_obj_valido if obxecto_param is None else None
        
    totais_globais = xestor_db.obter_totais_top_licitadores_filtrado(
        id_entidade=id_entidade_param, 
        obxecto=obxecto_param,
        termo_obxecto=termo_filtro_param
    )
        
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total empresas", f"{totais_globais['total_empresas']:,}".replace(",", "."))
    m2.metric("Total contratos", f"{totais_globais['total_contratos']:,}".replace(",", "."))
    m3.metric("Total facturación", f"{totais_globais['total_facturacion']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))
    m4.metric("Importe medio x contrato", f"{totais_globais['importe_medio_contrato']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))
    
    st.divider()

    col_tit, col_controis = st.columns([2.8, 1.2])
    with col_controis:
        criterio_orde_sel = st.selectbox(
            "Filtrar Top por:",
            options=["Total adxudicado", "Número de contratos", "Importe medio por contrato", "Maior contrato adxudicado"],
            index=0,
            key="select_criterio_orde_tab2"
        )
        limite_slider = st.number_input("Nº empresas:", min_value=5, max_value=500, value=100, step=5, key="slider_tab2")

    mapa_texto_titulo = {
        "Total adxudicado": "total adxudicado",
        "Número de contratos": "número de contratos",
        "Importe medio por contrato": "importe medio por contrato",
        "Maior contrato adxudicado": "maior contrato adxudicado"
    }
    texto_criterio = mapa_texto_titulo.get(criterio_orde_sel, "total adxudicado")

    with col_tit:
        st.markdown(f"### Top {limite_slider} Adxudicatarios por {texto_criterio}:")

    df_top = xestor_db.obter_top_licitadores_filtrado(
        limite=limite_slider,
        id_entidade=id_entidade_param,
        obxecto=obxecto_param,
        termo_obxecto=termo_filtro_param,
        criterio_orde=criterio_orde_sel
    )
        
    if not df_top.empty:
        top_n_contratos = int(df_top['Num_Contratos'].sum())
        top_n_facturacion = float(df_top['Total_Adxudicado_EUR'].sum())
        top_n_medio = top_n_facturacion / top_n_contratos if top_n_contratos > 0 else 0.0

        fmt_top_cnt = f"{top_n_contratos:,}".replace(",", ".")
        fmt_top_tf = f"{top_n_facturacion:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
        fmt_top_im = f"{top_n_medio:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")

        st.markdown(f"""
        <div style="background-color: #f8f9fa; padding: 10px 16px; border-radius: 8px; margin: 8px 0 16px 0; border: 1px solid #e2e8f0;">
            <span style="font-size: 0.8rem; color: #64748b; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;">Resumo do Top {len(df_top)}:</span>
            <div style="display: flex; gap: 28px; margin-top: 4px; flex-wrap: wrap;">
                <div><span style="font-size: 0.85rem; color: #475569;">Total contratos:</span><strong style="font-size: 1rem; color: #0f172a; margin-left: 5px;">{fmt_top_cnt}</strong></div>
                <div><span style="font-size: 0.85rem; color: #475569;">Total facturación:</span><strong style="font-size: 1rem; color: #0f172a; margin-left: 5px;">{fmt_top_tf}</strong></div>
                <div><span style="font-size: 0.85rem; color: #475569;">Importe medio x contrato:</span><strong style="font-size: 1rem; color: #0f172a; margin-left: 5px;">{fmt_top_im}</strong></div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Limítase a altura máxima a 600px para que amose varias decenas de filas e active o scroll interno
        altura_calculada = min((len(df_top) + 1) * 35 + 15, 600)
        
        st.dataframe(
            df_top.style.format({
                "Total_Adxudicado_EUR": "{:,.2f} €", 
                "Importe medio x contrato": "{:,.2f} €",
                "Maior_Contrato_EUR": "{:,.2f} €"
            }),
            width="stretch",
            hide_index=True,
            height=altura_calculada
        )
    else:
        st.warning("Non se atoparon licitadores que cumpran con tódolos filtros seleccionados.")

    st.divider()
    st.markdown("### ⏱️ Análise do Período de Actividade dos Licitadores (Top 50)")

    r1_col1, r1_col2 = st.columns(2)
    with r1_col1:
        st.markdown("#### 🆕 Máis Novos (Primeiro contrato máis recente)")
        df_novos = xestor_db.obter_ranking_actividade_licitadores("mais_novos", limite=50)
        if not df_novos.empty:
            st.dataframe(df_novos.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), use_container_width=True, hide_index=True, height=250)

    with r1_col2:
        st.markdown("#### 👴 Máis Vellos (Primeiro contrato máis antigo)")
        df_vellos = xestor_db.obter_ranking_actividade_licitadores("mais_vellos", limite=50)
        if not df_vellos.empty:
            st.dataframe(df_vellos.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), use_container_width=True, hide_index=True, height=250)

    r2_col1, r2_col2 = st.columns(2)
    with r2_col1:
        st.markdown("#### ⏳ Maior Traxectoria (Máis tempo activos)")
        df_mais_dur = xestor_db.obter_ranking_actividade_licitadores("mais_duracion", limite=50)
        if not df_mais_dur.empty:
            st.dataframe(df_mais_dur.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), use_container_width=True, hide_index=True, height=250)

    with r2_col2:
        st.markdown("#### ⚡ Menor Traxectoria (Menos tempo activos)")
        df_menos_dur = xestor_db.obter_ranking_actividade_licitadores("menos_duracion", limite=50)
        if not df_menos_dur.empty:
            st.dataframe(df_menos_dur.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), use_container_width=True, hide_index=True, height=250)