import streamlit as st
import pandas as pd
import xestor_db

def render():
    st.subheader("⚠️ Detección de Anomalías, Incidencias e Patronos de Contratación")
    st.markdown(
        "Panel centralizado de auditoría automática para identificar posibles patróns de **fraccionamento de contratos menores**, "
        "nivel de dependencia pública, anomalías nos identificadores NIF, e licitadores máis recorrentes."
    )
    
    st.divider()

    # --------------------------------------------------------------------------
    # 1. ALERTAS DE FRACCIONAMENTO DE CONTRATOS
    # --------------------------------------------------------------------------
    with st.container(border=True):
        st.markdown("### 🚨 1. Posibles Casos de Fraccionamento de Contratos")
        
        col_f1, col_f2, col_f3, col_f4 = st.columns(4)
        with col_f1:
            min_eur_param = st.number_input("Acumulado mínimo (€):", min_value=1000, max_value=500000, value=15000, step=1000, key="inc_min_eur")
        with col_f2:
            min_cnt_param = st.number_input("Mínimo contratos:", min_value=2, max_value=50, value=3, step=1, key="inc_min_cnt")
        with col_f3:
            max_dias_param = st.number_input("Xanela máxima (días):", min_value=30, max_value=1460, value=365, step=30, key="inc_max_dias")
        with col_f4:
            limite_alertas_param = st.number_input("Máx. alertas:", min_value=10, max_value=500, value=50, step=10, key="inc_lim_alertas")

        df_todos_orgs = xestor_db.obter_lista_organismos(limite=None)

        total_orgs = len(df_todos_orgs) if not df_todos_orgs.empty else 0
        fmt_total = f"{total_orgs:,}".replace(",", ".")
        texto_todos = f"Tódolos organismos ({fmt_total})"

        opcions_org = [None]
        mapa_nomes_org = {None: texto_todos}

        if not df_todos_orgs.empty:
            opcions_org.extend(df_todos_orgs['id_entidade'].tolist())
            for _, r in df_todos_orgs.iterrows():
                mapa_nomes_org[r['id_entidade']] = r['nome_entidade']

        id_org_filtro_frac = st.selectbox(
            "Filtrar alertas por organismo:",
            options=opcions_org,
            format_func=lambda x: mapa_nomes_org.get(x, texto_todos),
            index=0,
            key="select_org_alertas_fraccionamento"
        )

        df_alertas = xestor_db.obter_alertas_fraccionamento(
            min_contratos=min_cnt_param,
            min_acumulado_eur=min_eur_param,
            max_dias=max_dias_param,
            id_entidade=id_org_filtro_frac,
            limite=limite_alertas_param
        )

        if not df_alertas.empty:
            total_casos = len(df_alertas)
            total_contratos_alertados = int(df_alertas['Num_Contratos'].sum())
            total_importe_alertado = float(df_alertas['Total_Adxudicado_EUR'].sum())

            k1, k2, k3 = st.columns(3)
            k1.metric("Alertas detectadas", f"{total_casos:,}".replace(",", "."))
            k2.metric("Contratos implicados", f"{total_contratos_alertados:,}".replace(",", "."))
            fmt_tot_alert = f"{total_importe_alertado:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
            k3.metric("Volume total baixo sospeita", fmt_tot_alert)

            cols_mostrar_alertas = [
                "Organismo", "NIF", "Licitador", "Num_Contratos", 
                "Total_Adxudicado_EUR", "Importe_Medio_EUR", "Data_Inicio", "Data_Fin", "Dias_Intervalo"
            ]
            
            st.dataframe(
                df_alertas[cols_mostrar_alertas].style.format({
                    "Total_Adxudicado_EUR": "{:,.2f} €",
                    "Importe_Medio_EUR": "{:,.2f} €"
                }),
                width="stretch",
                hide_index=True,
                height=min((len(df_alertas) + 1) * 35 + 15, 300)
            )

            st.markdown("#### 🔎 Inspección Detallada dun Caso Detectado")
            opcions_inspeccion = [
                f"{r['Organismo']} ➔ {r['Licitador']} ({r['NIF']}) | {r['Num_Contratos']} cnts | {r['Total_Adxudicado_EUR']:,.2f} €"
                for _, r in df_alertas.iterrows()
            ]
            
            caso_seleccionado = st.selectbox("Selecciona un cluster para ver todos os seus contratos:", options=opcions_inspeccion, key="select_caso_fraccionamento")
            
            if caso_seleccionado:
                idx_sel = opcions_inspeccion.index(caso_seleccionado)
                fila_sel = df_alertas.iloc[idx_sel]
                
                with st.container(border=True):
                    st.markdown(f"**Organismo:** {fila_sel['Organismo']} | **Licitador:** {fila_sel['Licitador']} ({fila_sel['NIF']})")
                    st.markdown(f"**Intervalo temporal:** {fila_sel['Data_Inicio']} ➔ {fila_sel['Data_Fin']} ({fila_sel['Dias_Intervalo']} días)")
                    
                    df_det_inc = xestor_db.obter_contratos_cluster_fraccionamento(
                        nif=str(fila_sel['NIF']),
                        id_entidade=int(fila_sel['id_entidade']),
                        data_inicio=str(fila_sel['Data_Inicio']),
                        data_fin=str(fila_sel['Data_Fin'])
                    )
                    
                    if not df_det_inc.empty:
                        altura_tab = min((len(df_det_inc) + 1) * 38 + 15, 450)
                        st.dataframe(
                            df_det_inc.style.format({"Importe": "{:,.2f} €"}),
                            width="stretch",
                            hide_index=True,
                            height=altura_tab
                        )
                    else:
                        st.info("Non se atoparon rexistros detallados para este cluster.")
        else:
            st.success("✅ Non se detectaron alertas de fraccionamento cos parámetros seleccionados.")

    st.divider()

    # --------------------------------------------------------------------------
    # 2. CONTRATOS NO LIMIAR DO LÍMITE LEGAL
    # --------------------------------------------------------------------------
    st.markdown("### 🎯 2. Contratos Adxudicados no Limiar do Límite Legal (Ex. 14.000 € ➔ 14.999 €)")
    
    col_l1, col_l2, col_l3, col_l4 = st.columns([1, 1, 2, 1])
    with col_l1:
        min_limiar = st.number_input("Importe mínimo (€):", min_value=1000.0, max_value=40000.0, value=14000.0, step=500.0, key="lim_min_eur")
    with col_l2:
        max_limiar = st.number_input("Importe máximo (€):", min_value=1000.0, max_value=40000.0, value=14999.99, step=500.0, key="lim_max_eur")
    with col_l3:
        id_org_limiar = st.selectbox(
            "Filtrar por organismo:",
            options=opcions_org,
            format_func=lambda x: mapa_nomes_org.get(x, texto_todos),
            key="select_org_limiar_legal"
        )
    with col_l4:
        limite_limiar = st.number_input("Nº resultados:", min_value=10, max_value=10000, value=1000, step=100, key="lim_max_cnt")

    df_limiar = xestor_db.obter_contratos_limite_atipico(
        min_eur=min_limiar,
        max_eur=max_limiar,
        id_entidade=id_org_limiar,
        limite=int(limite_limiar)
    )

    if not df_limiar.empty:
        st.success(f"Amósanse {len(df_limiar):,} contratos axustados ao limiar seleccionado.".replace(",", "."))
        st.dataframe(
            df_limiar.style.format({"Importe": "{:,.2f} €"}),
            width="stretch",
            hide_index=True,
            height=min((len(df_limiar) + 1) * 35 + 15, 450)
        )
    else:
        st.info("Non se atoparon contratos nese rango de importes para o organismo seleccionado.")

    st.divider()

    # --------------------------------------------------------------------------
    # 3. TOP LICITADORES POR DEPENDENCIA PÚBLICA
    # --------------------------------------------------------------------------
    st.markdown("### 📊 3. Top Licitadores por Dependencia Pública")
    st.caption("Clasificación de empresas segundo o grao de concentración da súa facturación nun organismo dentro dun rango de % de dependencia.")

    col_dep1, col_dep2, col_dep3, col_dep4 = st.columns([1, 1, 2, 1])
    with col_dep1:
        pct_max_dep = st.number_input(
            "% Máximo dependencia:",
            min_value=0.0,
            max_value=100.0,
            value=100.0,
            step=5.0,
            key="num_pct_max_dep"
        )

    with col_dep2:
        pct_min_dep = st.number_input(
            "% Mínimo dependencia:",
            min_value=0.0,
            max_value=100.0,
            value=50.0,
            step=5.0,
            key="num_pct_min_dep"
        )

    with col_dep3:
        id_org_dep_filter = st.selectbox(
            "Filtrar por organismo específico:",
            options=opcions_org,
            format_func=lambda x: mapa_nomes_org.get(x, texto_todos),
            key="select_org_dependencia_top"
        )

    with col_dep4:
        limite_dep_top = st.number_input(
            "Nº resultados:",
            min_value=10,
            max_value=10000,
            value=1000,
            step=100,
            key="num_top_dep"
        )

    df_dep_ranking = xestor_db.obter_ranking_dependencia_licitadores(
        limite=int(limite_dep_top),
        id_entidade=id_org_dep_filter,
        pct_min=pct_min_dep,
        pct_max=pct_max_dep,
        min_contratos=2
    )

    if not df_dep_ranking.empty:
        st.success(f"Amósanse {len(df_dep_ranking):,} licitadores.".replace(",", "."))
        st.dataframe(
            df_dep_ranking.style.format({
                "Facturacion_Org_EUR": "{:,.2f} €",
                "Facturacion_Total_EUR": "{:,.2f} €",
                "Pct_Dependencia": "{:.1f} %"
            }),
            width="stretch",
            hide_index=True,
            height=min((len(df_dep_ranking) + 1) * 35 + 15, 450)
        )
    else:
        st.info("Non se atoparon datos de dependencia para os rangos e filtros seleccionados.")

    st.divider()

    # --------------------------------------------------------------------------
    # 4. ANÁLISE DE CONCENTRACIÓN E DEPENDENCIA POR ORGANISMO
    # --------------------------------------------------------------------------
    with st.container(border=True):
        st.markdown("### 🏛️ 4. Análise de Concentración e Dependencia por Organismo")
        st.caption("Distribución dos licitadores de cada organismo segundo o seu nivel de dependencia económica e concentración de contratos.")

        col_dep_emp, col_dep_org = st.columns([2, 2])
        with col_dep_emp:
            threshold_empresa_input = st.number_input(
                "1️⃣ Dependencia mínima da empresa (%):", 
                min_value=10.0, 
                max_value=100.0, 
                value=90.0, 
                step=5.0,
                help="Unha empresa considérase dependente se esta % da súa facturación vén de un único organismo.",
                key="input_threshold_dep_empresa"
            )
        with col_dep_org:
            threshold_organismo_input = st.number_input(
                "2️⃣ Concentración mínima no organismo para alerta (%):", 
                min_value=5.0, 
                max_value=100.0, 
                value=50.0, 
                step=5.0,
                help="% de contratos do organismo adxudicados a empresas que cumpren a condición 1.",
                key="input_threshold_dep_organismo"
            )

        df_org_dep = xestor_db.obter_analise_dependencia_organismos(
            pct_empresa_dep=threshold_empresa_input,
            limite=None
        )

        if not df_org_dep.empty:
            thresh_emp = int(threshold_empresa_input)
            thresh_org = int(threshold_organismo_input)

            col_sup = f"% lic. hiperdependentes (>={thresh_emp}%)"
            col_med = f"% lic. dependencia media (< {thresh_emp}% e >=25%)"
            col_inf = "% lic. baixa dependencia (<25%)"
            col_cnt = f"% concentración contratos (lic. >= {thresh_emp}%)"

            col_renames = {
                "Total_Licitadores": "Total Licitadores",
                "Num_Licitadores_Alta_Dep": f"Licitadores dep. >= {thresh_emp}%",
                "Pct_Licitadores_Alta_Dep": col_sup,
                "Pct_Licitadores_Media_Dep": col_med,
                "Pct_Licitadores_Baixa_Dep": col_inf,
                "Pct_Contratos_Alta_Dep": col_cnt
            }
            
            if "id_entidade" in df_org_dep.columns:
                df_org_dep = df_org_dep.drop(columns=["id_entidade"])

            df_mostrar = df_org_dep.rename(columns=col_renames)

            # Separación cos dous criterios independentes
            df_alta_dep = df_mostrar[df_mostrar[col_cnt] >= threshold_organismo_input]
            df_baixa_dep = df_mostrar[df_mostrar[col_cnt] < threshold_organismo_input]

            # TÁBOA 1: ORGANISMOS CON ALTA CONCENTRACIÓN
            st.markdown(f"#### 🔴 Organismos con {thresh_org}% ou máis de contratos en empresas con dependencia ≥ {thresh_emp}%")
            if not df_alta_dep.empty:
                st.success(f"Amósanse {len(df_alta_dep):,} organismos nesta categoría.".replace(",", "."))
                st.dataframe(
                    df_alta_dep.style.format({
                        col_sup: "{:.1f} %",
                        col_med: "{:.1f} %",
                        col_inf: "{:.1f} %",
                        col_cnt: "{:.1f} %"
                    }),
                    column_config={"Organismo": st.column_config.TextColumn("Organismo", width="medium")},
                    width="stretch",
                    hide_index=True,
                    height=min((len(df_alta_dep) + 1) * 35 + 15, 400)
                )
            else:
                st.info(f"Non hai organismos con concentación de contratos ≥ {thresh_org}% en empresas con dependencia ≥ {thresh_emp}%.")


            # TÁBOA 2: ORGANISMOS POR DEBAIXO
            st.markdown(f"#### 🟢 Organismos con menos do {thresh_org}% de contratos en empresas con dependencia ≥ {thresh_emp}%")
            if not df_baixa_dep.empty:
                st.info(f"Amósanse {len(df_baixa_dep):,} organismos nesta categoría.".replace(",", "."))
                st.dataframe(
                    df_baixa_dep.style.format({
                        col_sup: "{:.1f} %",
                        col_med: "{:.1f} %",
                        col_inf: "{:.1f} %",
                        col_cnt: "{:.1f} %"
                    }),
                    column_config={"Organismo": st.column_config.TextColumn("Organismo", width="medium")},
                    width="stretch",
                    hide_index=True,
                    height=min((len(df_baixa_dep) + 1) * 35 + 15, 400)
                )
            else:
                st.info(f"Non hai organismos nesta categoría.")
        else:
            st.info("Sen datos de organismos dispoñibles.")
            
        st.divider()

        # TÁBOA 3: RESUMO GLOBAL DE DEPENDENCIA MEDIA E RECONTO POR LIMIARES
        st.markdown("#### 📈 Dependencia Media e Estatísticas Estremas por Organismo")
        st.caption("Evolución da dependencia media dos provedores de cada organismo, xunto cos seus valores extremos e o número de empresas que cumpren cada limiar.")

        col_m_alta, col_m_baixa, _ = st.columns([1.5, 1.5, 1])
        with col_m_alta:
            pct_lim_alta = st.number_input(
                "Limiar Alta Dependencia (≥ %):",
                min_value=0.0,
                max_value=100.0,
                value=95.0,
                step=5.0,
                key="num_pct_lim_alta_org"
            )
        with col_m_baixa:
            pct_lim_baixa = st.number_input(
                "Limiar Baixa Dependencia (≤ %):",
                min_value=0.0,
                max_value=100.0,
                value=50.0,
                step=5.0,
                key="num_pct_lim_baixa_org"
            )

        df_resumo_dep = xestor_db.obter_resumo_dependencia_global_organismos(
            pct_alta=pct_lim_alta,
            pct_baixa=pct_lim_baixa,
            limite=None
        )

        if not df_resumo_dep.empty:
            val_alta_fmt = f"{int(pct_lim_alta)}%" if pct_lim_alta.is_integer() else f"{pct_lim_alta}%"
            val_baixa_fmt = f"{int(pct_lim_baixa)}%" if pct_lim_baixa.is_integer() else f"{pct_lim_baixa}%"

            col_alta_cnt = f"Nº Emp. Dep. ≥ {val_alta_fmt}"
            col_alta_pct = f"% Emp. ≥ {val_alta_fmt}"
            col_baixa_cnt = f"Nº Emp. Dep. ≤ {val_baixa_fmt}"
            col_baixa_pct = f"% Emp. ≤ {val_baixa_fmt}"

            df_resumo_dep = df_resumo_dep.rename(columns={
                "Nº Emp. Alta Dep.": col_alta_cnt,
                "Pct Emp. Alta Dep.": col_alta_pct,
                "Nº Emp. Baixa Dep.": col_baixa_cnt,
                "Pct Emp. Baixa Dep.": col_baixa_pct,
            })

            st.success(f"Amósanse {len(df_resumo_dep):,} organismos coas súas estatísticas xerais de dependencia.".replace(",", "."))
            st.dataframe(
                df_resumo_dep.style.format({
                    "Dependencia Media (%)": "{:.1f} %",
                    col_alta_pct: "{:.1f} %",
                    col_baixa_pct: "{:.1f} %"
                }),
                column_config={
                    "Organismo": st.column_config.TextColumn("Organismo", width="medium")
                },
                width="stretch",
                hide_index=True,
                height=450
            )
        else:
            st.info("Non se atoparon datos de organismos dispoñibles.")

    st.divider()

    # --------------------------------------------------------------------------
    # 5. LICITADORES / CLIENTES MÁIS DEPENDENTES
    # --------------------------------------------------------------------------
    st.markdown("### 🏢 5. Licitadores / Clientes Máis Dependentes")
    st.caption("Relación de provedores que concentran case a totalidade da súa facturación nun único organismo principal.")

    col_m_dep1, col_m_dep2, col_m_dep3 = st.columns([2, 1, 1])
    with col_m_dep1:
        id_org_dep_cli = st.selectbox(
            "Filtrar por organismo principal:",
            options=opcions_org,
            format_func=lambda x: mapa_nomes_org.get(x, texto_todos),
            key="select_org_dep_cli"
        )
    with col_m_dep2:
        min_cnt_cli_dep = st.number_input("Mínimo de contratos totais do licitador:", min_value=1, max_value=50, value=3, step=1, key="min_cnt_cli_dep")
    with col_m_dep3:
        lim_cli_dep = st.number_input("Nº licitadores:", min_value=10, max_value=200, value=100, step=10, key="lim_cli_dep")

    df_cli_dep = xestor_db.obter_clientes_mais_dependentes(
        min_contratos=min_cnt_cli_dep, 
        limite=lim_cli_dep,
        id_entidade=id_org_dep_cli
    )

    if not df_cli_dep.empty:
        st.dataframe(
            df_cli_dep.style.format({
                "Facturacion_Organismo_EUR": "{:,.2f} €",
                "Facturacion_Total_EUR": "{:,.2f} €",
                "Pct_Dependencia": "{:.1f} %"
            }),
            width="stretch",
            hide_index=True,
            height=min((len(df_cli_dep) + 1) * 35 + 15, 400)
        )
    else:
        st.info("Non se atoparon licitadores cos criterios de dependencia seleccionados.")

    st.divider()

    # --------------------------------------------------------------------------
    # 6. NIFS CON INCIDENCIAS E FORMATOS ATÍPICOS (CON LÍMITE E FILTRO POR TIPO)
    # --------------------------------------------------------------------------
    st.markdown("### 🪪 6. NIFs con Incidencias e Formatos Atípicos")
    st.caption("Identificación de empresas con NIFs curtos, identificadores comunitarios/estranxeiros ou formatos irregulares.")

    col_nif1, col_nif2 = st.columns([3, 1])
    
    with col_nif2:
        limite_nifs = st.number_input(
            "Nº resultados:",
            min_value=10,
            max_value=10000,
            value=1000,
            step=100,
            key="lim_nifs_inc_input"
        )

    # Recoller datos primeiro para ter os totais reais por casuística
    df_nifs_inc = xestor_db.obter_nifs_con_incidencias(limite=int(limite_nifs))

    opcions_base = [
        "Todas",
        "NIF Ausente / Valeiro",
        "NIF Estranxeiro / Comunitario",
        "NIF Curto (< 8 caracteres)",
        "Formato Atípico / Caracteres especiais"
    ]

    if not df_nifs_inc.empty:
        reconto = df_nifs_inc['Incidencia_NIF'].value_counts().to_dict()
        total_nifs = len(df_nifs_inc)
    else:
        reconto = {}
        total_nifs = 0

    mapa_rotulos = {
        "Todas": f"Todas ({total_nifs:,})".replace(",", "."),
        "NIF Ausente / Valeiro": f"NIF Ausente / Valeiro ({reconto.get('NIF Ausente / Valeiro', 0):,})".replace(",", "."),
        "NIF Estranxeiro / Comunitario": f"NIF Estranxeiro / Comunitario ({reconto.get('NIF Estranxeiro / Comunitario', 0):,})".replace(",", "."),
        "NIF Curto (< 8 caracteres)": f"NIF Curto (< 8 caracteres) ({reconto.get('NIF Curto (< 8 caracteres)', 0):,})".replace(",", "."),
        "Formato Atípico / Caracteres especiais": f"Formato Atípico / Caracteres especiais ({reconto.get('Formato Atípico / Caracteres especiais', 0):,})".replace(",", ".")
    }

    with col_nif1:
        tipo_incidencia_sel = st.selectbox(
            "Filtrar por tipo de incidencia:",
            options=opcions_base,
            format_func=lambda x: mapa_rotulos.get(x, x),
            key="select_tipo_incidencia_nif"
        )

    if not df_nifs_inc.empty:
        if tipo_incidencia_sel != "Todas":
            df_nifs_mostrar = df_nifs_inc[df_nifs_inc["Incidencia_NIF"] == tipo_incidencia_sel]
        else:
            df_nifs_mostrar = df_nifs_inc

        if not df_nifs_mostrar.empty:
            st.dataframe(
                df_nifs_mostrar.style.format({
                    "Facturacion_Total_EUR": "{:,.2f} €"
                }),
                width="stretch",
                hide_index=True,
                height=min((len(df_nifs_mostrar) + 1) * 35 + 15, 450)
            )
        else:
            st.info("Non se atoparon NIFs para o tipo de incidencia seleccionado.")
    else:
        st.success("✅ Non se detectaron NIFs con incidencias no rexistro.")

    st.divider()

    # --------------------------------------------------------------------------
    # 7. LICITADORES MÁIS RECORRENTES
    # --------------------------------------------------------------------------
    st.markdown("### 🔄 7. Licitadores Máis Recorrentes")
    st.caption("Empresas con alta frecuencia de contratación (contratos/ano e contratos/mes) e o seu organismo principal.")

    col_rec1, col_rec2 = st.columns([2, 1])
    with col_rec1:
        id_org_rec_filter = st.selectbox(
            "Filtrar recorrencia por organismo:",
            options=opcions_org,
            format_func=lambda x: mapa_nomes_org.get(x, texto_todos),
            key="select_org_recorrencia"
        )
    with col_rec2:
        lim_recorrentes = st.number_input("Nº licitadores recorrentes:", min_value=10, max_value=200, value=100, step=10, key="lim_recorrentes")

    df_recorrentes = xestor_db.obter_clientes_mais_recorrentes(limite=lim_recorrentes, id_entidade=id_org_rec_filter)

    if not df_recorrentes.empty:
        df_mostrar_rec = df_recorrentes[[
            "NIF", "Licitador", "Num_Contratos_Totais", "Anos_Activos", 
            "Contratos_Por_Ano", "Contratos_Por_Mes", "Facturacion_Total_EUR", "Organismo_Recorrente"
        ]].rename(columns={
            "Organismo_Recorrente": "Org. máis recorrente deste licitador"
        })

        st.dataframe(
            df_mostrar_rec.style.format({
                "Facturacion_Total_EUR": "{:,.2f} €",
                "Contratos_Por_Ano": "{:.1f} cnt/ano",
                "Contratos_Por_Mes": "{:.1f} cnt/mes"
            }),
            width="stretch",
            hide_index=True,
            height=min((len(df_mostrar_rec) + 1) * 35 + 15, 400)
        )
    else:
        st.info("Non se atoparon licitadores recorrentes cos filtros aplicados.")