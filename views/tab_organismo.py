import streamlit as st
import pandas as pd
import altair as alt
import xestor_db

def render():
    st.subheader("🏛️ Ficha Técnica do Organismo / Entidade Contratante")
    
    df_orgs = xestor_db.obter_lista_organismos(limite=2000)
    
    if not df_orgs.empty:
        termo_instant_org = st.text_input(
            "🔍 Busca instantánea de organismo (escribe 3 ou máis caracteres):",
            value=st.session_state.get("org_termo_busca", ""),
            placeholder="Ex: Sanidade, SERGAS, Educación, Ames...",
            key="input_instant_search_org"
        )
        st.session_state["org_termo_busca"] = termo_instant_org

        if len(termo_instant_org.strip()) >= 3:
            df_orgs_filtrado = df_orgs[df_orgs['nome_entidade'].str.contains(termo_instant_org, case=False, na=False)]
        else:
            df_orgs_filtrado = df_orgs.head(100)
            if termo_instant_org.strip():
                st.caption("⚠️ Escribe polo menos 3 caracteres para filtrar os resultados.")

        if not df_orgs_filtrado.empty:
            mapa_nomes_org = dict(zip(df_orgs_filtrado['id_entidade'], df_orgs_filtrado['nome_entidade']))
            opcions_ids = df_orgs_filtrado['id_entidade'].tolist()

            idx_previo = 0
            if st.session_state.get("org_id_sel") in opcions_ids:
                idx_previo = opcions_ids.index(st.session_state["org_id_sel"])

            id_org_sel = st.selectbox(
                "Organismo seleccionado:", 
                options=opcions_ids,
                format_func=lambda x: mapa_nomes_org.get(x, ""),
                index=idx_previo,
                key="select_resultado_organismo"
            )
            st.session_state["org_id_sel"] = id_org_sel

            if id_org_sel:
                nome_org_sel = mapa_nomes_org[id_org_sel]
                st.markdown(f"### {nome_org_sel}")
                
                st.markdown("### 📈 Evolución Temporal do Gasto")
                df_crono_org = xestor_db.obter_cronoloxia_organismo(id_org_sel)
                if not df_crono_org.empty:
                    chart_org = alt.Chart(df_crono_org).mark_bar().encode(
                        x=alt.X('Mes_Ano:N', title='Mes e Ano', sort=None),
                        y=alt.Y('Gasto_Mensual:Q', title='Gasto Mensual (€)', axis=alt.Axis(format=',.0f')),
                        tooltip=[
                            alt.Tooltip('Mes_Ano', title='Mes/Ano'),
                            alt.Tooltip('Gasto_Mensual:Q', title='Gasto Total (€)', format=',.2f')
                        ]
                    ).properties(height=320).interactive()
                    st.altair_chart(chart_org, use_container_width=True)

                st.divider()

                col_tit, col_controis = st.columns([2.8, 1.2])
                with col_controis:
                    criterio_orde_sel_org = st.selectbox(
                        "Filtrar Top por:",
                        options=["Total adxudicado", "Número de contratos", "Importe medio por contrato", "Maior contrato adxudicado"],
                        index=0,
                        key="select_criterio_orde_tab4"
                    )
                    limite_slider_org = st.number_input("Nº empresas:", min_value=5, max_value=500, value=100, step=5, key="slider_tab4")

                mapa_texto_titulo = {
                    "Total adxudicado": "total adxudicado",
                    "Número de contratos": "número de contratos",
                    "Importe medio por contrato": "importe medio por contrato",
                    "Maior contrato adxudicado": "maior contrato adxudicado"
                }
                texto_criterio = mapa_texto_titulo.get(criterio_orde_sel_org, "total adxudicado")

                with col_tit:
                    st.markdown(f"### Top {limite_slider_org} Licitadores por {texto_criterio}:")

                df_top_org = xestor_db.obter_top_licitadores_filtrado(
                    limite=limite_slider_org,
                    id_entidade=id_org_sel,
                    obxecto=None,
                    criterio_orde=criterio_orde_sel_org
                )

                if not df_top_org.empty:
                    top_n_contratos = int(df_top_org['Num_Contratos'].sum())
                    top_n_facturacion = float(df_top_org['Total_Adxudicado_EUR'].sum())
                    top_n_medio = top_n_facturacion / top_n_contratos if top_n_contratos > 0 else 0.0

                    fmt_top_cnt = f"{top_n_contratos:,}".replace(",", ".")
                    fmt_top_tf = f"{top_n_facturacion:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
                    fmt_top_im = f"{top_n_medio:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")

                    st.markdown(f"""
                    <div style="background-color: #f8f9fa; padding: 10px 16px; border-radius: 8px; margin: 8px 0 16px 0; border: 1px solid #e2e8f0;">
                        <span style="font-size: 0.8rem; color: #64748b; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;">Resumo do Top {len(df_top_org)}:</span>
                        <div style="display: flex; gap: 28px; margin-top: 4px; flex-wrap: wrap;">
                            <div><span style="font-size: 0.85rem; color: #475569;">Total contratos:</span><strong style="font-size: 1rem; color: #0f172a; margin-left: 5px;">{fmt_top_cnt}</strong></div>
                            <div><span style="font-size: 0.85rem; color: #475569;">Total facturación:</span><strong style="font-size: 1rem; color: #0f172a; margin-left: 5px;">{fmt_top_tf}</strong></div>
                            <div><span style="font-size: 0.85rem; color: #475569;">Importe medio x contrato:</span><strong style="font-size: 1rem; color: #0f172a; margin-left: 5px;">{fmt_top_im}</strong></div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    # CORRIXIDO: df_top_org en lugar de df_top_lic
                    altura_calculada = min((len(df_top_org) + 1) * 35 + 15, 350)
                    
                    st.dataframe(
                        df_top_org.style.format({
                            "Total_Adxudicado_EUR": "{:,.2f} €", 
                            "Importe medio x contrato": "{:,.2f} €",
                            "Maior_Contrato_EUR": "{:,.2f} €"
                        }),
                        width="stretch", hide_index=True, height=altura_calculada
                    )

                st.divider()
                st.markdown("### ⏱️ Período de Actividade dos Licitadores neste Organismo (Top 50)")

                r1_col1, r1_col2 = st.columns(2)
                with r1_col1:
                    st.markdown("#### 🆕 Máis Novos (Primeiro contrato máis recente)")
                    df_novos_org = xestor_db.obter_ranking_actividade_licitadores("mais_novos", limite=50, id_entidade=id_org_sel)
                    if not df_novos_org.empty:
                        st.dataframe(df_novos_org.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), width="stretch", hide_index=True, height=250)

                with r1_col2:
                    st.markdown("#### 👴 Máis Vellos (Primeiro contrato máis antigo)")
                    df_vellos_org = xestor_db.obter_ranking_actividade_licitadores("mais_vellos", limite=50, id_entidade=id_org_sel)
                    if not df_vellos_org.empty:
                        st.dataframe(df_vellos_org.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), width="stretch", hide_index=True, height=250)

                r2_col1, r2_col2 = st.columns(2)
                with r2_col1:
                    st.markdown("#### ⏳ Maior Traxectoria (Máis tempo activos)")
                    df_mais_dur_org = xestor_db.obter_ranking_actividade_licitadores("mais_duracion", limite=50, id_entidade=id_org_sel)
                    if not df_mais_dur_org.empty:
                        st.dataframe(df_mais_dur_org.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), width="stretch", hide_index=True, height=250)

                with r2_col2:
                    st.markdown("#### ⚡ Menor Traxectoria (Menos tempo activos)")
                    df_menos_dur_org = xestor_db.obter_ranking_actividade_licitadores("menos_duracion", limite=50, id_entidade=id_org_sel)
                    if not df_menos_dur_org.empty:
                        st.dataframe(df_menos_dur_org.style.format({"Meses": "{:d} m", "Num_Contratos": "{:,}"}), width="stretch", hide_index=True, height=250)

                st.divider()

                with st.container(border=True):
                    st.markdown(f"### 🏢 Consulta de Licitador en {nome_org_sel}")
                    
                    termo_instant_lic_org = st.text_input(
                        "🔍 Busca instantánea de licitador (escribe 3 ou máis caracteres):",
                        placeholder="Ex: ESPINOSA, JANSSEN, B28324176...",
                        key=f"input_instant_lic_org_{id_org_sel}"
                    )

                    if len(termo_instant_lic_org.strip()) >= 3:
                        df_lics_org = xestor_db.buscar_licitadores_organismo(id_org_sel, termo=termo_instant_lic_org, limite=100)
                    else:
                        df_lics_org = xestor_db.buscar_licitadores_organismo(id_org_sel, limite=100)
                        if termo_instant_lic_org.strip():
                            st.caption("⚠️ Escribe polo menos 3 caracteres para filtrar os resultados.")

                    if not df_lics_org.empty:
                        col_cnt = "Num_Contratos" if "Num_Contratos" in df_lics_org.columns else ("total" if "total" in df_lics_org.columns else None)
                        
                        if col_cnt:
                            opcions_lic_org = (df_lics_org['NIF'] + " - " + df_lics_org['Licitador'] + " (" + df_lics_org[col_cnt].astype(str) + ")").tolist()
                        else:
                            opcions_lic_org = (df_lics_org['NIF'] + " - " + df_lics_org['Licitador']).tolist()

                        sel_lic_org = st.selectbox("Resultados da busca (selecciona un):", options=opcions_lic_org, key=f"select_lic_org_{id_org_sel}")

                        if sel_lic_org:
                            nif_lic_sel = sel_lic_org.split(" - ")[0]
                            nome_lic_sel = sel_lic_org.split(" - ", 1)[1] if " - " in sel_lic_org else ""
                            if " (" in nome_lic_sel and nome_lic_sel.endswith(")"):
                                nome_lic_sel = nome_lic_sel.rsplit(" (", 1)[0]

                            st.markdown(f"#### 📊 Evolución Temporal das Licitacións de {nome_lic_sel}")
                            df_crono_lic_org = xestor_db.obter_cronoloxia_detallada_licitador(nif_lic_sel, id_entidade=id_org_sel)

                            if not df_crono_lic_org.empty:
                                num_orgs = df_crono_lic_org['Administración'].nunique()
                                leyenda_config = alt.Legend(orient='bottom', columns=2) if num_orgs <= 10 else None

                                chart_lic_org = alt.Chart(df_crono_lic_org).mark_bar().encode(
                                    x=alt.X('Mes_Ano:N', title='Mes e Ano', sort=None),
                                    y=alt.Y('Gasto_Mensual:Q', title='Gasto Mensual (€)', axis=alt.Axis(format=',.0f')),
                                    color=alt.Color('Administración:N', title='Organismo', legend=leyenda_config),
                                    tooltip=[
                                        alt.Tooltip('Mes_Ano', title='Mes/Ano'),
                                        alt.Tooltip('Administración:N', title='Organismo'),
                                        alt.Tooltip('Gasto_Mensual:Q', title='Gasto (€)', format=',.2f'),
                                        alt.Tooltip('Num_Contratos:Q', title='Nº Contratos')
                                    ]
                                ).properties(height=320).interactive()

                                st.altair_chart(chart_lic_org, use_container_width=True)

                            st.markdown(f"#### 📜 Contratos Adxudicados neste Organismo")
                            
                            # CORRIXIDO: Consulta de totais reais en SQL sen límite de 1000
                            totais_lic_org = xestor_db.obter_totais_licitador(nif_lic_sel, id_entidade=id_org_sel)

                            k1, k2, k3 = st.columns(3)
                            k1.metric("Total contratos", f"{totais_lic_org['total_contratos']:,}".replace(",", "."))
                            k2.metric("Total facturación", f"{totais_lic_org['total_facturacion']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))
                            k3.metric("Importe medio x contrato", f"{totais_lic_org['importe_medio']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))

                            # Carga de tódolos contratos sen recortar (limite=None)
                            df_contratos_lic_org = xestor_db.obter_detalle_contratos_licitador(nif_lic_sel, id_entidade=id_org_sel, limite=None)

                            if not df_contratos_lic_org.empty:
                                altura_calculada = min((len(df_contratos_lic_org) + 1) * 35 + 15, 450)
                                st.dataframe(
                                    df_contratos_lic_org.style.format({"Importe": "{:,.2f} €"}), 
                                    width="stretch", hide_index=True, height=altura_calculada
                                )

                st.divider()

                # TÁBOA DE DISTRIBUCIÓN POR OBXECTO DO CONTRATO CON BUSCADOR INSTANTÁNEO
                st.markdown("### 📦 Distribución por Obxecto do Contrato")

                df_obxectos_org = xestor_db.obter_resumo_obxectos_organismo(id_org_sel)

                if not df_obxectos_org.empty:
                    termo_instant_obx = st.text_input(
                        "🔍 Busca instantánea por obxecto ou licitador (escribe 3 ou máis caracteres):",
                        placeholder="Ex: farmacéuticos, sanitarios, Janssen, Medtronic...",
                        key=f"input_instant_obx_{id_org_sel}"
                    )

                    t_search = termo_instant_obx.strip().lower()

                    if len(t_search) >= 3:
                        df_mostrar_obx = df_obxectos_org[
                            df_obxectos_org['Obxecto do contrato'].astype(str).str.lower().str.contains(t_search, na=False) |
                            df_obxectos_org['Top Licitador'].astype(str).str.lower().str.contains(t_search, na=False)
                        ]
                    else:
                        df_mostrar_obx = df_obxectos_org

                    if not df_mostrar_obx.empty:
                        fmt_total_obx = f"{len(df_mostrar_obx):,}".replace(",", ".")
                        st.caption(f"Amósanse {fmt_total_obx} obxectos de contrato distintos rexistrados para este organismo.")
                        
                        st.dataframe(
                            df_mostrar_obx.style.format({
                                "Total contratos": "{:,}",
                                "Importe Total": "{:,.2f} €",
                                "Contratos Top Licitador": "{:,}",
                                "Importe Top Licitador": "{:,.2f} €"
                            }),
                            width="stretch",
                            hide_index=True,
                            height=min((len(df_mostrar_obx) + 1) * 35 + 15, 500)
                        )
                    else:
                        st.warning("Non se atoparon obxectos de contrato nin licitadores que coincidan coa busca.")
                else:
                    st.info("Non se atoparon obxectos de contrato para este organismo.")

                st.divider()
                st.markdown("### 🔄 Licitadores Máis Recorrentes neste Organismo")
                st.caption("Empresas con maior frecuencia de contratación (contratos/ano e contratos/mes) nesta entidade.")

                # 1. Fila de controis numéricos con step=100 e escritura manual libre
                c_f1, c_f2, c_f3, c_f4 = st.columns(4)

                with c_f1:
                    max_tot_param = st.number_input(
                        "Máx. contratos totais (0 = sen límite):",
                        min_value=0,
                        max_value=500000,
                        value=0,
                        step=100,
                        key=f"rec_org_max_tot_{id_org_sel}"
                    )

                with c_f2:
                    min_ano_param = st.number_input(
                        "Contratos / ano mín. (0 = sen límite):",
                        min_value=0,
                        max_value=50000,
                        value=0,
                        step=100,
                        key=f"rec_org_min_ano_{id_org_sel}"
                    )

                with c_f3:
                    min_mes_param = st.number_input(
                        "Contratos / mes mín. (0 = sen límite):",
                        min_value=0,
                        max_value=10000,
                        value=0,
                        step=100,
                        key=f"rec_org_min_mes_{id_org_sel}"
                    )

                with c_f4:
                    limite_rec_param = st.number_input(
                        "Nº licitadores:",
                        min_value=10,
                        max_value=2000,
                        value=100,
                        step=10,
                        key=f"rec_org_limite_{id_org_sel}"
                    )

                # 2. Carga dos datos base do organismo
                df_rec_org = xestor_db.obter_clientes_mais_recorrentes(limite=2000, id_entidade=id_org_sel)

                if not df_rec_org.empty:
                    # 3. Aplicación dos filtros (se o valor é maior ca 0)
                    if max_tot_param > 0:
                        df_rec_org = df_rec_org[df_rec_org['Num_Contratos_Totais'] <= max_tot_param]

                    if min_ano_param > 0:
                        df_rec_org = df_rec_org[df_rec_org['Contratos_Por_Ano'] >= min_ano_param]

                    if min_mes_param > 0:
                        df_rec_org = df_rec_org[df_rec_org['Contratos_Por_Mes'] >= min_mes_param]

                    total_filtrados = len(df_rec_org)

                    if total_filtrados > 0:
                        limite_num = int(limite_rec_param)
                        df_mostrar_rec_org = df_rec_org.head(limite_num)[[
                            "NIF", "Licitador", "Num_Contratos_Totais", "Anos_Activos", 
                            "Contratos_Por_Ano", "Contratos_Por_Mes", "Facturacion_Total_EUR"
                        ]]

                        fmt_total_filtrados = f"{total_filtrados:,}".replace(",", ".")
                        fmt_cant_amosada = f"{len(df_mostrar_rec_org):,}".replace(",", ".")
                        
                        st.success(f"Atopáronse {fmt_total_filtrados} licitadores recorrentes que cumpren os criterios neste organismo (amósanse os {fmt_cant_amosada} primeiros).")

                        st.dataframe(
                            df_mostrar_rec_org.style.format({
                                "Facturacion_Total_EUR": "{:,.2f} €",
                                "Contratos_Por_Ano": "{:.1f} cnt/ano",
                                "Contratos_Por_Mes": "{:.1f} cnt/mes"
                            }),
                            width="stretch",
                            hide_index=True,
                            height=min((len(df_mostrar_rec_org) + 1) * 35 + 15, 450)
                        )
                    else:
                        st.info("Non se atoparon licitadores recorrentes que cumpran con tódolos criterios de filtrado seleccionados.")
                else:
                    st.info("Non se atoparon licitadores recorrentes para este organismo.")