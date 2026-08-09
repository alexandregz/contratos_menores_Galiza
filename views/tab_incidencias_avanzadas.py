import streamlit as st
import pandas as pd
import altair as alt
import xestor_db

def render():
    st.subheader("🔬 Auditoría Avanzada de Anomalias e Fraccionamento")
    st.caption(
        "Panel de intelixencia forense para a detección de patróns atípicos, axustes de umbral, "
        "concentracións temporais estacionais, empresas volátiles e monopolios sectoriais."
    )
    
    st.divider()

    mapa_meses_nomes = {
        1: "Xaneiro", 2: "Febreiro", 3: "Marzo", 4: "Abril",
        5: "Maio (Pico pre-electoral)", 6: "Xuño", 7: "Xullo", 8: "Agosto",
        9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Decembro (Peche orzamentario)"
    }

    # Cargar lista completa de organismos para os filtros visuais con nome limpo
    df_todos_orgs_audit = xestor_db.obter_lista_organismos(limite=None)
    opcions_org_audit = [None]
    mapa_nomes_org_audit = {None: f"Tódolos organismos ({len(df_todos_orgs_audit):,})".replace(",", ".")}

    if not df_todos_orgs_audit.empty:
        opcions_org_audit.extend(df_todos_orgs_audit['id_entidade'].tolist())
        for _, r in df_todos_orgs_audit.iterrows():
            mapa_nomes_org_audit[r['id_entidade']] = r['nome_entidade']

    # ==========================================================================
    # A1. PICOS MENSUAIS GLOBAIS (12 MESES ACUMULADOS EN TODA A BD)
    # ==========================================================================
    with st.container(border=True):
        st.markdown("### 📊 A1. Detección de Picos Mensuais Globais (12 Meses Acumulados)")
        st.caption("Analiza a distribución do gasto porcentual nos 12 meses do ano agrupando tódolos anos rexistrados para detectar o 'Efecto Decembro' ou picos cíclicos estacionais.")

        col_a1_1, col_a1_2, col_a1_3 = st.columns([1.5, 2, 1])
        
        with col_a1_1:
            mes_sel_num_a1 = st.selectbox(
                "Mes a analizar / destacar:",
                options=list(mapa_meses_nomes.keys()),
                format_func=lambda x: mapa_meses_nomes[x],
                index=11,  # Por defecto Decembro (12)
                key="select_mes_pico_audit_a1"
            )

        with col_a1_2:
            id_org_chart_sel_a1 = st.selectbox(
                "Filtrar gráfico por organismo:",
                options=opcions_org_audit,
                format_func=lambda x: mapa_nomes_org_audit.get(x, ""),
                key="select_org_chart_pico_a1"
            )

        with col_a1_3:
            min_pct_pico_a1 = st.number_input(
                "% Mínima do gasto no mes:",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                step=5.0,
                key="input_min_pct_pico_a1"
            )

        df_meses_a1 = xestor_db.obter_distribucion_gasto_mensual_global(
            mes_destacado=mes_sel_num_a1, 
            id_entidade=id_org_chart_sel_a1
        )

        if not df_meses_a1.empty:
            nome_mes_curto_a1 = mapa_meses_nomes[mes_sel_num_a1].split(" ")[0]
            
            chart_a1 = alt.Chart(df_meses_a1).mark_bar().encode(
                x=alt.X("Mes_Nome:N", title="Mes", sort=None),
                y=alt.Y("Porcentaxe_Gasto:Q", title="% do Gasto Anual Total", axis=alt.Axis(format='.1f')),
                color=alt.condition(
                    alt.datum.E_Destacado == True,
                    alt.value("#e53e3e"),
                    alt.value("#cbd5e1")
                ),
                tooltip=[
                    alt.Tooltip("Mes_Nome:N", title="Mes"),
                    alt.Tooltip("Porcentaxe_Gasto:Q", title="% do Gasto", format=".2f"),
                    alt.Tooltip("Total_Gasto:Q", title="Total (€)", format=",.2f"),
                    alt.Tooltip("Total_Contratos:Q", title="Contratos")
                ]
            ).properties(height=280)

            st.markdown(f"#### 📈 Distribución Porcentual do Gasto Mensual (Destacado: {nome_mes_curto_a1})")
            st.altair_chart(chart_a1, use_container_width=True)

        df_org_pico_a1 = xestor_db.obter_organismos_pico_mensual(
            mes_pico=mes_sel_num_a1, 
            min_pct=min_pct_pico_a1, 
            limite=None
        )

        if not df_org_pico_a1.empty:
            total_orgs_r_a1 = len(df_org_pico_a1)
            fmt_tot_a1 = f"{total_orgs_r_a1:,}".replace(",", ".")
            
            col_gasto_pico_a1 = f"Gasto_{nome_mes_curto_a1}_EUR"
            col_cnt_pico_a1 = f"Contratos_{nome_mes_curto_a1}"
            col_pct_pico_a1 = f"Pct_Gasto_{nome_mes_curto_a1}"

            df_mostrar_pico_a1 = df_org_pico_a1.rename(columns={
                "Gasto_Pico_EUR": col_gasto_pico_a1,
                "Gasto_Total_Ano_EUR": "Gasto_Total_EUR",
                "Contratos_Pico": col_cnt_pico_a1,
                "Pct_Gasto_Pico": col_pct_pico_a1
            })

            st.markdown(f"#### 🏆 Clasificación dos {fmt_tot_a1} Organismos en {nome_mes_curto_a1}")
            st.success(f"Amósanse tódolos organismos ordenados de maior a menor % de gasto acumulado en {nome_mes_curto_a1}.")

            st.dataframe(
                df_mostrar_pico_a1.style.format({
                    col_gasto_pico_a1: "{:,.2f} €",
                    "Gasto_Total_EUR": "{:,.2f} €",
                    col_pct_pico_a1: "{:.1f} %"
                }),
                width="stretch",
                hide_index=True,
                height=min((len(df_mostrar_pico_a1) + 1) * 35 + 15, 400)
            )

    st.divider()

    # ==========================================================================
    # A2. PICOS TEMPORAIS POR RANGO DE DATAS CRONOLÓXICO (EX: MANDATO 2023-2027)
    # ==========================================================================
    with st.container(border=True):
        st.markdown("### 🗓️ A2. Análise por Rango de Datas Cronolóxico (Ex. Mandato 2023 - 2027)")
        st.caption(
            "Permite seleccionar un período de datas exacto (ex: xaneiro de 2023 a marzo de 2027) para avaliar a evolución mes a mes "
            "e ver se o orzamento se concentra anomalamente en determinados meses (ex. Maio pre-electoral)."
        )

        st.markdown("#### 1. Definir o Período Temporal de Análise")
        r2_c1, r2_c2, r2_c3, r2_c4 = st.columns(4)
        
        with r2_c1:
            ano_ini_sel_a2 = st.number_input("Ano inicio:", min_value=2015, max_value=2030, value=2023, step=1, key="audit_pico_ano_ini_a2")
        with r2_c2:
            mes_ini_sel_a2 = st.selectbox("Mes inicio:", options=list(range(1, 13)), format_func=lambda x: mapa_meses_nomes[x], index=0, key="audit_pico_mes_ini_a2")
            
        with r2_c3:
            ano_fin_sel_a2 = st.number_input("Ano fin:", min_value=2015, max_value=2030, value=2027, step=1, key="audit_pico_ano_fin_a2")
        with r2_c4:
            mes_fin_sel_a2 = st.selectbox("Mes fin:", options=list(range(1, 13)), format_func=lambda x: mapa_meses_nomes[x], index=2, key="audit_pico_mes_fin_a2")

        st.divider()

        st.markdown("#### 2. Parámetros de Picos e Organismo")
        r3_c1, r3_c2, r3_c3 = st.columns([1.5, 2, 1])

        with r3_c1:
            mes_pico_sel_a2 = st.selectbox(
                "Mes a analizar / destacar:",
                options=list(mapa_meses_nomes.keys()),
                format_func=lambda x: mapa_meses_nomes[x],
                index=4,  # Maio por defecto
                key="select_mes_pico_custom_a2"
            )

        with r3_c2:
            id_org_chart_sel_a2 = st.selectbox(
                "Filtrar gráfico por organismo:",
                options=opcions_org_audit,
                format_func=lambda x: mapa_nomes_org_audit.get(x, ""),
                key="select_org_chart_custom_pico_a2"
            )

        with r3_c3:
            min_pct_pico_a2 = st.number_input(
                "% Mínima do gasto no mes:",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                step=5.0,
                key="input_min_pct_custom_pico_a2"
            )

        nome_mes_analizado_a2 = mapa_meses_nomes[mes_pico_sel_a2].split(" ")[0]
        label_rango_a2 = f"{mapa_meses_nomes[mes_ini_sel_a2]} {ano_ini_sel_a2} ➔ {mapa_meses_nomes[mes_fin_sel_a2]} {ano_fin_sel_a2}"

        df_crono_a2 = xestor_db.obter_distribucion_gasto_cronoloxico(
            ano_inicio=int(ano_ini_sel_a2),
            mes_inicio=int(mes_ini_sel_a2),
            ano_fin=int(ano_fin_sel_a2),
            mes_fin=int(mes_fin_sel_a2),
            mes_destacado=int(mes_pico_sel_a2),
            id_entidade=id_org_chart_sel_a2
        )

        if not df_crono_a2.empty:
            chart_crono_a2 = alt.Chart(df_crono_a2).mark_bar().encode(
                x=alt.X("Ano_Mes:N", title="Evolución Cronolóxica (Mes / Ano)", sort=None),
                y=alt.Y("Total_Gasto:Q", title="Gasto Total (€)", axis=alt.Axis(format=',.0f')),
                color=alt.condition(
                    alt.datum.E_Destacado == True,
                    alt.value("#e53e3e"),
                    alt.value("#cbd5e1")
                ),
                tooltip=[
                    alt.Tooltip("Ano_Mes:N", title="Período"),
                    alt.Tooltip("Total_Gasto:Q", title="Gasto (€)", format=",.2f"),
                    alt.Tooltip("Porcentaxe_Gasto:Q", title="% no Rango", format=".2f"),
                    alt.Tooltip("Total_Contratos:Q", title="Contratos")
                ]
            ).properties(height=300).interactive()

            st.markdown(f"#### 📊 Evolución Mensual Cronolóxica ({label_rango_a2})")
            st.caption(f"As barras en vermello destacan os meses de **{nome_mes_analizado_a2}** dentro do intervalo seleccionado.")
            st.altair_chart(chart_crono_a2, use_container_width=True)

        df_org_pico_a2 = xestor_db.obter_organismos_pico_rango_temporal(
            ano_inicio=int(ano_ini_sel_a2),
            mes_inicio=int(mes_ini_sel_a2),
            ano_fin=int(ano_fin_sel_a2),
            mes_fin=int(mes_fin_sel_a2),
            mes_pico=int(mes_pico_sel_a2),
            min_pct=min_pct_pico_a2,
            limite=None
        )

        if not df_org_pico_a2.empty:
            total_orgs_r_a2 = len(df_org_pico_a2)
            fmt_tot_a2 = f"{total_orgs_r_a2:,}".replace(",", ".")
            
            col_gasto_pico_a2 = f"Gasto_{nome_mes_analizado_a2}_EUR"
            col_cnt_pico_a2 = f"Contratos_{nome_mes_analizado_a2}"
            col_pct_pico_a2 = f"Pct_Gasto_{nome_mes_analizado_a2}"

            df_mostrar_pico_a2 = df_org_pico_a2.rename(columns={
                "Gasto_Pico_EUR": col_gasto_pico_a2,
                "Gasto_Total_Periodo_EUR": "Gasto_Total_Rango_EUR",
                "Contratos_Pico": col_cnt_pico_a2,
                "Contratos_Totais_Periodo": "Contratos_Totais_Rango",
                "Pct_Gasto_Pico": col_pct_pico_a2
            })

            st.markdown(f"#### 🏆 Clasificación dos {fmt_tot_a2} Organismos ({label_rango_a2})")
            st.success(f"Amósanse tódolos organismos ordenados polo % de gasto concentrado en {nome_mes_analizado_a2} durante o rango temporal seleccionado.")

            st.dataframe(
                df_mostrar_pico_a2.style.format({
                    col_gasto_pico_a2: "{:,.2f} €",
                    "Gasto_Total_Rango_EUR": "{:,.2f} €",
                    col_pct_pico_a2: "{:.1f} %"
                }),
                width="stretch",
                hide_index=True,
                height=min((len(df_mostrar_pico_a2) + 1) * 35 + 15, 450)
            )
        else:
            st.info(f"Non se atoparon datos de gasto para o rango {label_rango_a2}.")

    st.divider()

    # ==========================================================================
    # B. "EMPRESAS COMETA" (RISCO DE INSOLVENCIA OU CREACIÓN AD-HOC)
    # ==========================================================================
    with st.container(border=True):
        st.markdown("### ☄️ B. \"Empresas Cometa\" (Alta Volatilidade e Curta Traxectoria)")
        st.caption("Detecta empresas sen historial previo que concentran un alto volume de contratos nun período moi curto (<= 6 meses) nun mesmo organismo e despois desaparecen.")

        # 1. Primeiro recollemos os parámetros numéricos
        c_b1, c_b2 = st.columns(2)
        with c_b1:
            max_meses_vida = st.number_input("Vida activa máxima (meses):", min_value=1, max_value=24, value=6, step=1, key="cometa_max_meses_b")
        with c_b2:
            min_cnt_cometa = st.number_input("Mínimo de contratos adxudicados:", min_value=2, max_value=50, value=4, step=1, key="cometa_min_cnt_b")

        # 2. Reconto dinámico de empresas cometa por organismo con estes dous parámetros
        mapa_reconto_cometas = xestor_db.obter_reconto_cometas_por_organismo(
            max_meses=int(max_meses_vida), 
            min_contratos=int(min_cnt_cometa)
        )

        total_cometas_global = sum(mapa_reconto_cometas.values())

        # Construímos as opcións do selectbox co total dinámico exacto
        opcions_org_cometa = [None]
        mapa_rotulos_cometa = {None: f"Tódolos organismos ({total_cometas_global:,})".replace(",", ".")}

        if not df_todos_orgs_audit.empty:
            for _, r in df_todos_orgs_audit.iterrows():
                id_ent = r['id_entidade']
                cnt_cometas_org = mapa_reconto_cometas.get(id_ent, 0)
                # Só se engade ou amosa co seu reconto dinámico de cometas
                opcions_org_cometa.append(id_ent)
                mapa_rotulos_cometa[id_ent] = f"{r['nome_entidade']} ({cnt_cometas_org:,})".replace(",", ".")

        # 3. Desplegable de organismos con totais dinámicos de cometas
        id_org_cometa = st.selectbox(
            "Filtrar por organismo (entre paréntese nº empresas cometa do org.):",
            options=opcions_org_cometa,
            format_func=lambda x: mapa_rotulos_cometa.get(x, ""),
            key=f"select_org_cometa_dinamico_{max_meses_vida}_{min_cnt_cometa}"
        )

        # 4. Obter e amosar os datos filtrados
        df_cometas = xestor_db.obter_empresas_cometa(
            max_meses=int(max_meses_vida), 
            min_contratos=int(min_cnt_cometa),
            id_entidade=id_org_cometa
        )

        if not df_cometas.empty:
            # Definir marcas exactas no eixe X para só ter números enteiros (1, 2, 3, 4, 5, 6...)
            marcas_meses = list(range(1, int(max_meses_vida) + 1))

            chart_b = alt.Chart(df_cometas).mark_circle(size=120).encode(
                x=alt.X(
                    "Meses_Activos:Q", 
                    title="Meses de Actividade Reais",
                    axis=alt.Axis(
                        format="d", 
                        values=marcas_meses
                    ),
                    scale=alt.Scale(domain=[0.5, int(max_meses_vida) + 0.5])
                ),
                y=alt.Y(
                    "Facturacion_Total_EUR:Q", 
                    title="Facturación Acumulada (€)", 
                    axis=alt.Axis(format=',.0f'),
                    scale=alt.Scale(domainMin=0)
                ),
                color=alt.Color("Organismo_Principal:N", title="Organismo Principal"),
                size=alt.Size("Num_Contratos:Q", title="Nº Contratos"),
                tooltip=[
                    alt.Tooltip("NIF:N", title="NIF"),
                    alt.Tooltip("Licitador:N", title="Licitador"),
                    alt.Tooltip("Organismo_Principal:N", title="Organismo"),
                    alt.Tooltip("Primeiro_Contrato:N", title="Primeiro Contrato"),
                    alt.Tooltip("Num_Contratos:Q", title="Nº Contratos"),
                    alt.Tooltip("Facturacion_Total_EUR:Q", title="Facturación (€)", format=",.2f")
                ]
            ).properties(height=320).interactive()
            

            st.markdown("#### 🎯 Mapa de Dispersión: Traxectoria vs Facturación")
            st.altair_chart(chart_b, use_container_width=True)

            st.markdown("#### 📋 Relación de Empresas Cometa Identificadas")
            
            total_cometas_amosados = len(df_cometas)
            fmt_total_cometas = f"{total_cometas_amosados:,}".replace(",", ".")
            st.success(f"Atopáronse {fmt_total_cometas} empresas cometa que cumpren os criterios seleccionados.")

            cols_cometa = ["NIF", "Licitador", "Organismo_Principal", "Primeiro_Contrato", "Num_Contratos", "Facturacion_Total_EUR", "Meses_Activos"]
            
            st.dataframe(
                df_cometas[cols_cometa].style.format({"Facturacion_Total_EUR": "{:,.2f} €"}),
                column_config={
                    "Organismo_Principal": st.column_config.TextColumn("Organismo Principal"),
                    "Primeiro_Contrato": st.column_config.TextColumn("Primeiro Contrato")
                },
                width="stretch",
                hide_index=True,
                height=min((len(df_cometas) + 1) * 35 + 15, 350)
            )
        else:
            st.info("Non se atoparon empresas que se axusten ao patrón cometa cos parámetros seleccionados.")

    st.divider()

    # ==========================================================================
    # C. DETECCIÓN DE "MONOPOLIOS TRANSVERSAIS"
    # ==========================================================================
    with st.container(border=True):
        st.markdown("### 🌐 C. Detección de \"Monopolios Transversais\"")
        st.caption("Identificación de empresas que manteñen un dominio exclusivo (80% - 100% de cuota) sobre un concepto ou obxecto específico a través de múltiples concellos e organismos.")

        termo_concepto = st.text_input(
            "🔍 Filtrar obxecto / concepto específico (escribe 3 ou máis caracteres):",
            placeholder="Ex: iluminación, festas, auditoría, socorrismo, limpeza...",
            key="input_monopolio_termo_c"
        )

        termo_val = termo_concepto.strip() if len(termo_concepto.strip()) >= 3 else None
        df_monopolios = xestor_db.obter_monopolios_transversais(termo_obxecto=termo_val, min_organismos=2)

        if not df_monopolios.empty:
            st.success(f"Detectáronse {len(df_monopolios):,} conceptos con alta dominancia dun único provedor.".replace(",", "."))
            
            st.dataframe(
                df_monopolios.style.format({
                    "Facturacion_Concepto_EUR": "{:,.2f} €",
                    "Pct_Cuota_Mercado": "{:.1f} %"
                }),
                width="stretch",
                hide_index=True,
                height=min((len(df_monopolios) + 1) * 35 + 15, 400)
            )
        else:
            st.info("Non se atoparon situacións de dominancia exclusiva para o criterio introducido.")