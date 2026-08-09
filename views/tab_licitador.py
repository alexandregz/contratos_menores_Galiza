import streamlit as st
import pandas as pd
import altair as alt
import xestor_db

def render():
    st.subheader("🏢 Ficha Técnica Individual de Licitador")
    
    termo_input = st.text_input(
        "🔍 Busca instantánea de licitador (escribe 3 ou máis caracteres):",
        value=st.session_state.get("lic_termo_busca", ""),
        placeholder="Ex: JANSSEN, B28324176, YLLA...",
        key="input_licitador_temp"
    )
    st.session_state["lic_termo_busca"] = termo_input

    if len(termo_input.strip()) >= 3:
        df_filtrado = xestor_db.buscar_licitadores(termo=termo_input, limite=100)
    else:
        df_filtrado = xestor_db.buscar_licitadores(limite=100)
        if termo_input.strip():
            st.caption("⚠️ Escribe polo menos 3 caracteres para filtrar os resultados.")
        
    if not df_filtrado.empty:
        opcions = (df_filtrado['NIF'] + " - " + df_filtrado['Licitador']).tolist()
        
        idx_previo = 0
        if st.session_state.get("lic_seleccion") in opcions:
            idx_previo = opcions.index(st.session_state["lic_seleccion"])

        seleccion = st.selectbox("Resultados da busca (selecciona un):", opcions, index=idx_previo, key="select_licitador_temp")
        st.session_state["lic_seleccion"] = seleccion

        if seleccion:
            nif_sel = seleccion.split(" - ")[0]
            nome_sel = seleccion.split(" - ", 1)[1] if " - " in seleccion else ""

            st.markdown("### 📋 Datos de Identificación")
            c1, c2, c3 = st.columns([1, 2, 1.5])
            with c1:
                st.markdown("**NIF:**")
                st.code(nif_sel, language=None)
            with c2:
                st.markdown("**Nome da Empresa / Persoa:**")
                st.code(nome_sel, language=None)
            with c3:
                tooltip_nif = "A ➔ S.A. | B ➔ S.L. | F ➔ Cooperativa | G ➔ Asociación | Autónomo / Persoa Física"
                st.markdown("**Forma Xurídica (NIF):**", help=tooltip_nif)
                st.code(xestor_db.obter_forma_xuridica_nif(nif_sel), language=None)

            c4, c5, c6 = st.columns([1.5, 1.5, 1.5])
            with c4:
                st.markdown("**Palabras clave / Sector:**")
                st.code(xestor_db.obter_palabras_clave_licitador(nif_sel, top_n=3), language=None)
            with c5:
                st.markdown("**Período de Actividade:**")
                st.code(xestor_db.obter_rango_actividade_licitador(nif_sel), language=None)
            with c6:
                st.markdown("**Dependencia (% Cliente Top):**")
                st.code(xestor_db.obter_dependencia_publica_licitador(nif_sel), language=None)

            c7, c8, c9 = st.columns([1.5, 1.5, 1.5])
            ritmo_data = xestor_db.obter_ritmo_contratacion_licitador(nif_sel)
            with c7:
                st.markdown("**Ritmo Anual (Contratos/Ano):**")
                st.code(ritmo_data["cnt_por_ano"], language=None)
            with c8:
                st.markdown("**Ritmo Mensual (Contratos/Mes):**")
                st.code(ritmo_data["cnt_por_mes"], language=None)
            with c9:
                st.markdown("**Perfil de Contratación:**")
                st.code(ritmo_data["perfil"], language=None)

            df_cli = xestor_db.obter_clientes_licitador(nif_sel)
            df_crono_det = xestor_db.obter_cronoloxia_detallada_licitador(nif_sel)

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("### 📈 Evolución Temporal Global (por Organismos)")
                if not df_crono_det.empty:
                    num_organismos = df_crono_det['Administración'].nunique()
                    leyenda_config = alt.Legend(orient='bottom', columns=2) if num_organismos <= 4 else None

                    chart = alt.Chart(df_crono_det).mark_bar().encode(
                        x=alt.X('Mes_Ano:N', title='Mes e Ano', sort=None),
                        y=alt.Y('Gasto_Mensual:Q', title='Gasto Mensual (€)', axis=alt.Axis(format=',.0f')),
                        color=alt.Color('Administración:N', title='Organismo', legend=leyenda_config),
                        tooltip=[
                            alt.Tooltip('Mes_Ano', title='Mes/Ano'),
                            alt.Tooltip('Administración:N', title='Organismo'),
                            alt.Tooltip('Gasto_Mensual:Q', title='Gasto (€)', format=',.2f'),
                            alt.Tooltip('Num_Contratos:Q', title='Nº Contratos')
                        ]
                    ).properties(height=380).interactive()
                    st.altair_chart(chart, use_container_width=True)
                else:
                    st.info("Sen datos temporais.")

            with col2:
                st.markdown("### 🏛️ Clientes (Organismos)")
                if not df_cli.empty:
                    cols_mostrar = ["Administración", "Num_Contratos", "Facturacion_Total", "Importe medio x contrato"]
                    st.dataframe(
                        df_cli[cols_mostrar].style.format({"Facturacion_Total": "{:,.2f} €", "Importe medio x contrato": "{:,.2f} €"}), 
                        use_container_width=True, hide_index=True
                    )
                else:
                    st.info("Sen clientes rexistrados.")

            st.markdown("### 🧵 Detalle Global de Contratos Adxudicados")

            id_org_filtro = id_org_sel if 'id_org_sel' in locals() or 'id_org_sel' in globals() else None

            # Totais globais reais
            totais_lic = xestor_db.obter_totais_licitador(nif_sel, id_entidade=id_org_filtro)

            m1, m2, m3 = st.columns(3)
            m1.metric("Total contratos", f"{totais_lic['total_contratos']:,}".replace(",", "."))
            m2.metric("Total facturación", f"{totais_lic['total_facturacion']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))
            m3.metric("Importe medio x contrato", f"{totais_lic['importe_medio']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))

            # Carga de contratos incluíndo columna ID
            df_detalle = xestor_db.obter_detalle_contratos_licitador(nif_sel, id_entidade=id_org_filtro, limite=None)

            if not df_detalle.empty:
                termo_filtro_id = st.text_input(
                    "🔍 Filtrar por ID de contrato, descrición ou organismo:",
                    placeholder="Ex: 12458, farmacéuticos, SERGAS...",
                    key=f"input_filtro_id_lic_{nif_sel}"
                )

                if termo_filtro_id.strip():
                    t_busca = termo_filtro_id.strip().lower()
                    df_mostrar_det = df_detalle[
                        df_detalle['ID'].astype(str).str.lower().str.contains(t_busca, na=False) |
                        df_detalle['Descricion'].astype(str).str.lower().str.contains(t_busca, na=False) |
                        df_detalle['Organismo'].astype(str).str.lower().str.contains(t_busca, na=False)
                    ]
                else:
                    df_mostrar_det = df_detalle

                st.dataframe(
                    df_mostrar_det.style.format({"Importe": "{:,.2f} €"}),
                    column_config={
                        "ID": st.column_config.NumberColumn("ID", format="%d")
                    },
                    width="stretch",
                    hide_index=True,
                    height=min((len(df_mostrar_det) + 1) * 35 + 15, 500)
                )
            else:
                st.info("Non se atoparon contratos para este licitador cos filtros aplicados.")

            st.divider()

            # COLECTOR DE FILTRADO POR ORGANISMO
            with st.container(border=True):
                st.markdown("### 📊 Evolución Temporal e Contratos Filtrados por Organismo")

                total_contratos_lic = int(df_cli['Num_Contratos'].sum()) if not df_cli.empty else 0
                opcion_todos = f"Todos ({total_contratos_lic:,}".replace(",", ".") + ")"

                mapa_org_id = {opcion_todos: None}
                mapa_org_nome = {opcion_todos: "Todos"}

                if not df_cli.empty:
                    for _, r in df_cli.iterrows():
                        fmt_cnt = f"{r['Num_Contratos']:,}".replace(",", ".")
                        label = f"{r['Administración']} ({fmt_cnt})"
                        mapa_org_id[label] = int(r['id_entidade'])
                        mapa_org_nome[label] = r['Administración']

                sel_org_crono = st.selectbox("Selecciona un organismo para filtrar os datos:", options=list(mapa_org_id.keys()), key=f"select_org_crono_{nif_sel}")

                id_entidade_filtrada = mapa_org_id.get(sel_org_crono)
                nome_org_seleccionado = mapa_org_nome.get(sel_org_crono, "Todos")

                df_crono_org_sel = xestor_db.obter_cronoloxia_detallada_licitador(nif_sel, id_entidade=id_entidade_filtrada)

                if not df_crono_org_sel.empty:
                    num_orgs_filt = df_crono_org_sel['Administración'].nunique()
                    leyenda_config_filt = alt.Legend(orient='bottom', columns=2) if num_orgs_filt <= 10 else None

                    chart_filt = alt.Chart(df_crono_org_sel).mark_bar().encode(
                        x=alt.X('Mes_Ano:N', title='Mes e Ano', sort=None),
                        y=alt.Y('Gasto_Mensual:Q', title='Gasto Mensual (€)', axis=alt.Axis(format=',.0f')),
                        color=alt.Color('Administración:N', title='Organismo', legend=leyenda_config_filt),
                        tooltip=[
                            alt.Tooltip('Mes_Ano', title='Mes/Ano'),
                            alt.Tooltip('Administración:N', title='Organismo'),
                            alt.Tooltip('Gasto_Mensual:Q', title='Gasto (€)', format=',.2f'),
                            alt.Tooltip('Num_Contratos:Q', title='Nº Contratos')
                        ]
                    ).properties(height=350).interactive()
                    
                    st.altair_chart(chart_filt, use_container_width=True)

                st.markdown(f"#### 📜 Detalle de Contratos Adxudicados por Organismo: {nome_org_seleccionado}")

                # 1. Totaís reais calculados directamente en SQL sen límites
                totais_f = xestor_db.obter_totais_licitador(nif_sel, id_entidade=id_entidade_filtrada)

                k1, k2, k3 = st.columns(3)
                k1.metric("Total contratos", f"{totais_f['total_contratos']:,}".replace(",", "."))
                k2.metric("Total facturación", f"{totais_f['total_facturacion']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))
                k3.metric("Importe medio x contrato", f"{totais_f['importe_medio']:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))

                # 2. Carga dos contratos sen límite (limite=None)
                df_contratos_filtrados = xestor_db.obter_detalle_contratos_licitador(nif_sel, id_entidade=id_entidade_filtrada, limite=None)

                if not df_contratos_filtrados.empty:
                    altura_taboa_f = min((len(df_contratos_filtrados) + 1) * 35 + 15, 500)
                    st.dataframe(
                        df_contratos_filtrados.style.format({"Importe": "{:,.2f} €"}), 
                        width="stretch", 
                        hide_index=True, 
                        height=altura_taboa_f
                    )
    else:
        st.warning("Non se atopou ningún licitador con eses criterios.")