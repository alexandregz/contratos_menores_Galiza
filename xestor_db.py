# antes de cada consulta emprego @st.cache_data(ttl=3600, show_spinner=False) para cachear querys
#   xa que os datos NON van cambiar
#
# tamén se mete en RAM os datos, ver "PRAGMAs para acelerar a lectura en discos mecánicos (HD)"

import sqlite3
import pandas as pd
import re
import os
import logging
import time
from collections import Counter
import streamlit as st

# ==============================================================================
# XESTOR DE LOGS DE CONSULTAS SQL
# ==============================================================================
LOGS_DIR = "logs"
SQL_LOG_FILE = os.path.join(LOGS_DIR, "queries_sql.log")

def registrar_sql(sql_statement: str):
    """Callback que escribe cada consulta SQL executada nun arquivo dentro de logs/."""
    try:
        # Ignoramos as subconsultas internas que fai o motor FTS5 de SQLite
        if "contratos_fts_" in sql_statement:
            return

        os.makedirs(LOGS_DIR, exist_ok=True)
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        sql_limpa = " ".join(sql_statement.split())
        with open(SQL_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {sql_limpa}\n")
    except Exception:
        pass


def obter_conexion():
    """Abre a conexión aplicando optimizacións de I/O e rastrexo de consultas SQL."""
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"❌ A base de datos non existe na ruta: '{DB_PATH}'.")
    
    conn = sqlite3.connect(DB_PATH)
    
    # 📝 REGISTRO AUTOMÁTICO DE TODAS AS CONSULTAS SQL
    conn.set_trace_callback(registrar_sql)
    
    # # PRAGMAs para acelerar a lectura en discos mecánicos (HD)
    # conn.execute("PRAGMA journal_mode = WAL;")        # Escrituras/Lecturas concorrentes
    # conn.execute("PRAGMA cache_size = -64000;")       # Reserva 64 MB de RAM para a caché de SQLite
    # conn.execute("PRAGMA temp_store = MEMORY;")       # Táboas temporais en RAM
    # conn.execute("PRAGMA mmap_size = 1073741824;")    # Mapea ata 1 GB do ficheiro SQLite directamente en RAM

    # PRAGMAs de ultra-velocidade para contornas de SÓ LECTURA
    conn.execute("PRAGMA query_only = ON;")          # Desactiva xestión de transaccións de escritura
    conn.execute("PRAGMA journal_mode = OFF;")       # Sen ficheiro diario de transaccións
    conn.execute("PRAGMA synchronous = OFF;")        # Desactiva o procesado de espera de disco
    conn.execute("PRAGMA cache_size = -128000;")     # Amplía a caché a 128 MB de RAM
    conn.execute("PRAGMA temp_store = MEMORY;")       # Táboas temporais e ordenacións directamente en RAM
    conn.execute("PRAGMA mmap_size = 2147483648;")    # Mapea ata 2 GB de BD directamente na memoria do sistema
    
    return conn


# ==============================================================================
# RESOLUCIÓN DINÁMICA E LOXADO DE DB_PATH
# ==============================================================================
def obter_db_path() -> str:
    """Devolve a ruta da base de datos.
    
    Prioriza a variable de contorno DB_PATH se existe e o ficheiro é válido;
    se non, usa a ruta local xunto ao propio script (Windows, Mac e Linux).
    """
    env_path = os.environ.get("DB_PATH")
    
    # 1. Se se definiu DB_PATH no .env ou no sistema e o ficheiro existe
    if env_path and os.path.exists(env_path):
        logging.info(f"💻 [xestor_db] Usando DB_PATH do contorno: '{env_path}'")
        return env_path

    # 2. Ruta local por defecto (o directorio do propio xestor_db.py / app_streamlit.py)
    base_dir = os.path.dirname(os.path.abspath(__file__))
    local_path = os.path.join(base_dir, "contratos_menores.sqlite")
    
    logging.info(f"📂 [xestor_db] Usando ruta local relativa: '{local_path}'")
    return local_path

# Avalíase unha única vez ao importar o módulo
DB_PATH = obter_db_path()

# Verificación inicial da existencia do ficheiro SQLite
if os.path.exists(DB_PATH):
    tamano_mb = os.path.getsize(DB_PATH) / (1024 * 1024)
    logging.info(f"✅ [xestor_db] Base de datos ATOPADA en '{DB_PATH}' ({tamano_mb:.2f} MB)")
else:
    logging.error(f"❌ [xestor_db] ERRO CRÍTICO: Non se atopa a base de datos en '{DB_PATH}'")



# ==============================================================================
# CONSULTAS DE LICITADORES
# ==============================================================================
@st.cache_data(ttl=3600, show_spinner="⏳ Recollendo top licitadores...")
def obter_top_licitadores(limite: int = 20) -> pd.DataFrame:
    """Devolve as empresas co maior volume de facturación total."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            l.nif AS NIF, 
            l.nome_canonical AS Licitador, 
            COUNT(c.id) AS Num_Contratos, 
            SUM(c.importe_eur) AS Total_Adxudicado_EUR,
            MAX(c.importe_eur) AS Maior_Contrato_EUR
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        GROUP BY l.nif
        ORDER BY Total_Adxudicado_EUR DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=(limite,))
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_top_licitadores' (limite={limite}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df

@st.cache_data(ttl=3600, show_spinner="⏳ Recollendo evolución mensual...")
def obter_cronoloxia_licitador(nif: str, id_entidade: int = None) -> pd.DataFrame:
    """Devolve a evolución mensual de facturación para un licitador concreto, opcionalmente filtrada por organismo."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["nif_licitador = ?"]
    params = [nif]
    
    if id_entidade is not None:
        where_clauses.append("id_entidade = ?")
        params.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    query = f"""
        SELECT 
            ano || '-' || printf('%02d', mes) AS Mes_Ano, 
            SUM(importe_eur) AS Gasto_Mensual,
            COUNT(id) AS Volume_Contratos
        FROM contratos
        {where_str}
        GROUP BY ano, mes
        ORDER BY ano ASC, mes ASC;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_cronoloxia_licitador' (NIF={nif}, ID_Entidade={id_entidade}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df

@st.cache_data(ttl=3600, show_spinner="⏳ Analizando entidades...")
def obter_clientes_licitador(nif: str) -> pd.DataFrame:
    """Devolve as entidades que máis contrataron a un licitador concreto, o ID do organismo e a media por contrato."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            e.id_entidade,
            e.nome_entidade AS Administración,
            COUNT(c.id) AS Num_Contratos,
            SUM(c.importe_eur) AS Facturacion_Total,
            AVG(c.importe_eur) AS "Importe medio x contrato"
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        WHERE c.nif_licitador = ?
        GROUP BY e.id_entidade
        ORDER BY Facturacion_Total DESC;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=(nif,))
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_clientes_licitador' (NIF={nif}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df

@st.cache_data(ttl=3600, show_spinner="🔎 Analizando obxectos de contrato...")
def obter_lista_obxectos_contrato(limite: int = 100, id_entidade: int = None, termo: str = None) -> pd.DataFrame:
    """Devolve os obxectos de contrato distintos máis frecuentes e o seu número de contratos,
    con filtro por entidade e procura por palabras soltas (modo AND)."""
    where_clauses = ["obxecto IS NOT NULL", "TRIM(obxecto) != ''"]
    params = []
    
    if id_entidade is not None:
        where_clauses.append("id_entidade = ?")
        params.append(id_entidade)

    if termo and len(termo.strip()) >= 3:
        t_limpo = termo.strip()
        if t_limpo.startswith('"') and t_limpo.endswith('"'):
            where_clauses.append("UPPER(obxecto) LIKE ?")
            params.append(f"%{t_limpo[1:-1].upper()}%")
        else:
            for p in t_limpo.split():
                if p:
                    where_clauses.append("UPPER(obxecto) LIKE ?")
                    params.append(f"%{p.upper()}%")
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    params.append(limite)
    
    query = f"""
        SELECT obxecto, COUNT(*) AS total
        FROM contratos
        {where_str}
        GROUP BY obxecto
        ORDER BY total DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        return pd.read_sql_query(query, conn, params=params)

@st.cache_data(ttl=3600, show_spinner="🔎 Analizando nº total de obxectos de contrato...")
def obter_total_obxectos_distintos(id_entidade: int = None, termo: str = None) -> int:
    """Devolve o número total real de obxectos de contrato distintos (sen límite)."""
    where_clauses = ["obxecto IS NOT NULL", "TRIM(obxecto) != ''"]
    params = []
    
    if id_entidade is not None:
        where_clauses.append("id_entidade = ?")
        params.append(id_entidade)

    if termo and len(termo.strip()) >= 3:
        t_limpo = termo.strip()
        if t_limpo.startswith('"') and t_limpo.endswith('"'):
            where_clauses.append("UPPER(obxecto) LIKE ?")
            params.append(f"%{t_limpo[1:-1].upper()}%")
        else:
            for p in t_limpo.split():
                if p:
                    where_clauses.append("UPPER(obxecto) LIKE ?")
                    params.append(f"%{p.upper()}%")
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    query = f"SELECT COUNT(DISTINCT obxecto) FROM contratos {where_str};"
    with obter_conexion() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        res = cursor.fetchone()
        return res[0] if res else 0


@st.cache_data(ttl=3600, show_spinner="🔎 Obtendo ranking de licitadores...")
def obter_top_licitadores_filtrado(
    limite: int = 20, 
    id_entidade: int = None, 
    obxecto: str = None,
    termo_obxecto: str = None,
    criterio_orde: str = "Total adxudicado"
) -> pd.DataFrame:
    """Devolve o ranking de licitadores aplicando filtros opcionais e criterio de ordenación dinámico."""
    t_inicio = time.perf_counter()
    
    where_clauses = []
    params = []
    
    if id_entidade is not None:
        where_clauses.append("c.id_entidade = ?")
        params.append(id_entidade)
        
    if obxecto and obxecto.strip():
        where_clauses.append("c.obxecto = ?")
        params.append(obxecto)
    elif termo_obxecto and len(termo_obxecto.strip()) >= 3:
        t_limpo = termo_obxecto.strip()
        if t_limpo.startswith('"') and t_limpo.endswith('"'):
            where_clauses.append("UPPER(c.obxecto) LIKE ?")
            params.append(f"%{t_limpo[1:-1].upper()}%")
        else:
            for p in t_limpo.split():
                if p:
                    where_clauses.append("UPPER(c.obxecto) LIKE ?")
                    params.append(f"%{p.upper()}%")
        
    where_str = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    
    mapa_orde = {
        "Total adxudicado": "Total_Adxudicado_EUR DESC",
        "Número de contratos": "Num_Contratos DESC",
        "Importe medio por contrato": '"Importe medio x contrato" DESC',
        "Maior contrato adxudicado": "Maior_Contrato_EUR DESC"
    }
    orde_sql = mapa_orde.get(criterio_orde, "Total_Adxudicado_EUR DESC")
    
    query = f"""
        SELECT 
            l.nif AS NIF, 
            l.nome_canonical AS Licitador, 
            COUNT(c.id) AS Num_Contratos, 
            SUM(c.importe_eur) AS Total_Adxudicado_EUR,
            AVG(c.importe_eur) AS "Importe medio x contrato",
            MAX(c.importe_eur) AS Maior_Contrato_EUR
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        {where_str}
        GROUP BY l.nif
        ORDER BY {orde_sql}
        LIMIT ?;
    """
    params.append(limite)
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_top_licitadores_filtrado' (Orde: {criterio_orde}) -> {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def obter_totais_licitador(nif: str, id_entidade: int = None) -> dict:
    """Devolve os totais reais (contratos, facturación total e importe medio) dun licitador sen límites."""
    where_clauses = ["nif_licitador = ?"]
    params = [nif]
    
    if id_entidade is not None:
        where_clauses.append("id_entidade = ?")
        params.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    query = f"""
        SELECT 
            COUNT(id) AS total_contratos,
            COALESCE(SUM(importe_eur), 0) AS total_facturacion,
            COALESCE(AVG(importe_eur), 0) AS importe_medio
        FROM contratos
        {where_str};
    """
    with obter_conexion() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        row = cursor.fetchone()
        
    return {
        "total_contratos": row[0] or 0,
        "total_facturacion": row[1] or 0.0,
        "importe_medio": row[2] or 0.0
    }


@st.cache_data(ttl=3600, show_spinner="⏳ Recollendo lista detallada de contratos...")
def obter_detalle_contratos_licitador(nif: str, id_entidade: int = None, limite: int = None) -> pd.DataFrame:
    """Devolve a lista detallada de contratos adxudicados a un licitador, opcionalmente filtrada por organismo."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["c.nif_licitador = ?"]
    params = [nif]
    
    if id_entidade is not None:
        where_clauses.append("c.id_entidade = ?")
        params.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    limit_clause = ""
    if limite is not None:
        limit_clause = "LIMIT ?"
        params.append(limite)
    
    query = f"""
        SELECT 
            c.id AS ID,
            c.data_publicacion AS Data,
            e.nome_entidade AS Organismo,
            c.obxecto AS Descricion,
            c.importe_eur AS Importe
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        {where_str}
        ORDER BY c.importe_eur DESC
        {limit_clause};
    """
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_detalle_contratos_licitador' (NIF={nif}, ID_Entidade={id_entidade}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df



# @st.cache_data(ttl=3600, show_spinner=False)
@st.cache_data(ttl=3600, show_spinner="⏳ Recollendo top de licitadores...")
def obter_totais_top_licitadores_filtrado(
    id_entidade: int = None, 
    obxecto: str = None, 
    termo_obxecto: str = None
) -> dict:
    """Devolve os totais globais (empresas, contratos, facturación e media) para os filtros seleccionados."""
    t_inicio = time.perf_counter()
    
    where_clauses = []
    params = []
    
    if id_entidade is not None:
        where_clauses.append("c.id_entidade = ?")
        params.append(id_entidade)
        
    if obxecto and obxecto.strip():
        where_clauses.append("c.obxecto = ?")
        params.append(obxecto)
    elif termo_obxecto and len(termo_obxecto.strip()) >= 3:
        t_limpo = termo_obxecto.strip()
        if t_limpo.startswith('"') and t_limpo.endswith('"'):
            where_clauses.append("UPPER(c.obxecto) LIKE ?")
            params.append(f"%{t_limpo[1:-1].upper()}%")
        else:
            for p in t_limpo.split():
                if p:
                    where_clauses.append("UPPER(c.obxecto) LIKE ?")
                    params.append(f"%{p.upper()}%")
        
    where_str = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    
    query = f"""
        SELECT 
            COUNT(DISTINCT c.nif_licitador) AS total_empresas,
            COUNT(c.id) AS total_contratos,
            COALESCE(SUM(c.importe_eur), 0) AS total_facturacion,
            COALESCE(AVG(c.importe_eur), 0) AS importe_medio_contrato
        FROM contratos c
        {where_str};
    """
    
    with obter_conexion() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        row = cursor.fetchone()
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_totais_top_licitadores_filtrado' -> Executado en {duracion:.2f} ms")
    
    return {
        "total_empresas": row[0] or 0,
        "total_contratos": row[1] or 0,
        "total_facturacion": row[2] or 0.0,
        "importe_medio_contrato": row[3] or 0.0
    }

@st.cache_data(ttl=3600, show_spinner=False)
def obter_forma_xuridica_nif(nif: str) -> str:
    """Devolve a descrición da forma xurídica segundo o formato e carácter inicial do NIF."""
    if not nif or not nif.strip():
        return "Non determinado"
        
    nif_limpo = nif.strip().upper()
    
    if nif_limpo.startswith("BCE"):
        return "Entidade Estranxeira / BCE (Bélxica)"
        
    prefixos_ue = ('BE', 'FR', 'DE', 'NL', 'IT', 'PT', 'GB', 'LU', 'IE', 'AT', 'DK', 'SE', 'FI', 'PL', 'CZ')
    if nif_limpo.startswith(prefixos_ue) or len(nif_limpo) > 9:
        return "Entidade Estranxeira / Comunitaria"
        
    letra = nif_limpo[0]
    
    if letra == 'A':
        return "Sociedade Anónima (S.A.)"
    elif letra == 'B':
        return "Sociedade de Resp. Limitada (S.L.)"
    elif letra == 'F':
        return "Cooperativa"
    elif letra == 'G':
        return "Asociación ou Fundación"
    elif letra in ['Q', 'P', 'S']:
        return "Org público / Entidade relixiosa"
    elif letra in ['X', 'Y', 'Z'] or letra.isdigit():
        return "Autónomo / Persoa Física"
    else:
        return "Outras ent. / Non determinado"

@st.cache_data(ttl=3600, show_spinner=False)
def obter_palabras_clave_licitador(nif: str, top_n: int = 4) -> str:
    """Extrae as palabras clave máis frecuentes do obxecto dos contratos dun licitador."""
    t_inicio = time.perf_counter()
    query = "SELECT obxecto FROM contratos WHERE nif_licitador = ? AND obxecto IS NOT NULL;"
    
    with obter_conexion() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (nif,))
        filas = cursor.fetchall()
        
    if not filas:
        return "Sen datos"

    stop_words = {
        'para', 'sobre', 'como', 'mais', 'polo', 'pola', 'polos', 'polas', 'este', 'esta', 
        'deste', 'desta', 'entre', 'senon', 'cada', 'calquera', 'outros', 'outras',
        'servizo', 'servizos', 'servicio', 'servicios', 'subministro', 'subministros', 
        'suministro', 'suministros', 'contrato', 'contratos', 'adquisicion', 'adquisición', 
        'realizacion', 'realización', 'prestacion', 'prestación', 'lote', 'lotes', 
        'mantenemento', 'mantenimiento', 'mantemento', 'xestion', 'gestión', 'xestión',
        'obra', 'obras', 'subministración', 'subministracións', 'asistencia', 'tecnica', 'técnica'
    }

    palabras = []
    for (texto,) in filas:
        palabras_texto = re.findall(r'\b[a-zA-ZA-ZáéíóúÁÉÍÓÚñÑüÜ]{4,}\b', texto.lower())
        for p in palabras_texto:
            if p not in stop_words:
                palabras.append(p.capitalize())

    if not palabras:
        return "Xenérico"

    mais_frecuentes = [palabra for palabra, _ in Counter(palabras).most_common(top_n)]
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_palabras_clave_licitador' (NIF={nif}) -> {len(mais_frecuentes)} palabras clave en {duracion:.2f} ms")
    
    return ", ".join(mais_frecuentes)

@st.cache_data(ttl=3600, show_spinner=False)
def obter_rango_actividade_licitador(nif: str) -> str:
    """Devolve a data do primeiro e último contrato adxudicado ao licitador."""
    t_inicio = time.perf_counter()
    query = "SELECT MIN(data_publicacion), MAX(data_publicacion) FROM contratos WHERE nif_licitador = ?;"
    
    with obter_conexion() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (nif,))
        row = cursor.fetchone()
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_rango_actividade_licitador' (NIF={nif}) -> {duracion:.2f} ms")
    
    if not row or not row[0] or not row[1]:
        return "Sen datos"
        
    return f"{row[0]} ➔ {row[1]}"

@st.cache_data(ttl=3600, show_spinner="⏳ Calculando a porcentaxe de facturación...")
def obter_dependencia_publica_licitador(nif: str) -> str:
    """Calcula a porcentaxe de facturación concentrada no organismo cliente principal."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            e.nome_entidade,
            SUM(c.importe_eur) AS facturacion
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        WHERE c.nif_licitador = ?
        GROUP BY e.id_entidade
        ORDER BY facturacion DESC;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=(nif,))
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_dependencia_publica_licitador' (NIF={nif}) -> {duracion:.2f} ms")
    
    if df.empty or df['facturacion'].sum() == 0:
        return "Sen datos"
        
    total_facturado = df['facturacion'].sum()
    top_cliente_fact = df.iloc[0]['facturacion']
    top_cliente_nome = df.iloc[0]['nome_entidade']
    
    porcentaxe = (top_cliente_fact / total_facturado) * 100
    
    return f"{porcentaxe:.1f}% ({top_cliente_nome})"

@st.cache_data(ttl=3600, show_spinner="⏳ Calculando evolución mensual de facturación...")
def obter_cronoloxia_detallada_licitador(nif: str, id_entidade: int = None) -> pd.DataFrame:
    """Devolve a evolución mensual de facturación e contratos desagregada por organismo para barras apiladas."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["c.nif_licitador = ?"]
    params = [nif]
    
    if id_entidade is not None:
        where_clauses.append("c.id_entidade = ?")
        params.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    query = f"""
        SELECT 
            c.ano || '-' || printf('%02d', c.mes) AS Mes_Ano, 
            e.nome_entidade AS Administración,
            SUM(c.importe_eur) AS Gasto_Mensual,
            COUNT(c.id) AS Num_Contratos
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        {where_str}
        GROUP BY c.ano, c.mes, e.id_entidade
        ORDER BY c.ano ASC, c.mes ASC;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_cronoloxia_detallada_licitador' (NIF={nif}, ID_Entidade={id_entidade}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df

@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo ritmo/frecuencia de contratación...")
def obter_ritmo_contratacion_licitador(nif: str) -> dict:
    """Calcula o ritmo/frecuencia de contratación dun licitador (contratos por ano/mes activo e perfil)."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            COUNT(id) AS total_contratos,
            COUNT(DISTINCT ano) AS anos_activos,
            COUNT(DISTINCT (ano || '-' || printf('%02d', mes))) AS meses_activos
        FROM contratos
        WHERE nif_licitador = ? AND ano IS NOT NULL;
    """
    with obter_conexion() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (nif,))
        row = cursor.fetchone()

    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_ritmo_contratacion_licitador' (NIF={nif}) -> {duracion:.2f} ms")

    if not row or not row[0] or row[0] == 0:
        return {
            "cnt_por_ano": "0.0 cnt/ano",
            "cnt_por_mes": "0.0 cnt/mes",
            "perfil": "Sen datos"
        }

    tot_cnt = row[0]
    anos_act = row[1] or 1
    meses_act = row[2] or 1

    cnt_ano = tot_cnt / anos_act
    cnt_mes = tot_cnt / meses_act

    perfil = "Provedor recorrente" if cnt_mes >= 1.0 else "Adxudicatario puntual / discontinuo"

    return {
        "cnt_por_ano": f"{cnt_ano:.1f} cnt/ano ({anos_act}a)",
        "cnt_por_mes": f"{cnt_mes:.1f} cnt/mes ({meses_act}m)",
        "perfil": perfil
    }


@st.cache_data(ttl=3600, show_spinner="⏳ Buscando licitadores...")
def buscar_licitadores(termo: str = None, limite: int = 100) -> pd.DataFrame:
    """Procura licitadores polo NIF ou Nome directamente en SQLite sen limites de precarga."""
    t_inicio = time.perf_counter()
    
    if termo and len(termo.strip()) >= 3:
        query = """
            SELECT nif AS NIF, nome_canonical AS Licitador
            FROM licitadores
            WHERE UPPER(nif) LIKE ? OR UPPER(nome_canonical) LIKE ?
            ORDER BY nome_canonical ASC
            LIMIT ?;
        """
        param_termo = f"%{termo.strip().upper()}%"
        params = (param_termo, param_termo, limite)
    else:
        query = """
            SELECT l.nif AS NIF, l.nome_canonical AS Licitador
            FROM licitadores l
            JOIN contratos c ON l.nif = c.nif_licitador
            GROUP BY l.nif
            ORDER BY SUM(c.importe_eur) DESC
            LIMIT ?;
        """
        params = (limite,)

    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)

    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'buscar_licitadores' (termo='{termo}') -> {len(df)} resultados en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo ranking de actividades...")
def obter_ranking_actividade_licitadores(criterio: str, limite: int = 50, id_entidade: int = None) -> pd.DataFrame:
    """Devolve rankings de licitadores segundo o seu rango temporal de actividade, opcionalmente filtrados por organismo e ordenados por Num_Contratos DESC."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["c.data_publicacion IS NOT NULL", "c.data_publicacion != ''"]
    params = []
    
    if id_entidade is not None:
        where_clauses.append("c.id_entidade = ?")
        params.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_clauses)

    order_by = {
        'mais_novos': "MIN(c.data_publicacion) DESC, COUNT(c.id) DESC, MAX(c.data_publicacion) DESC",
        'mais_vellos': "MIN(c.data_publicacion) ASC, COUNT(c.id) DESC, MAX(c.data_publicacion) ASC",
        'mais_duracion': "(julianday(MAX(c.data_publicacion)) - julianday(MIN(c.data_publicacion))) DESC, COUNT(c.id) DESC",
        'menos_duracion': "(julianday(MAX(c.data_publicacion)) - julianday(MIN(c.data_publicacion))) ASC, COUNT(c.id) DESC"
    }.get(criterio, "MIN(c.data_publicacion) DESC, COUNT(c.id) DESC")

    query = f"""
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos,
            MIN(c.data_publicacion) AS Data_Inicio,
            MAX(c.data_publicacion) AS Data_Fin,
            CAST(ROUND((julianday(MAX(c.data_publicacion)) - julianday(MIN(c.data_publicacion))) / 30.4375) AS INTEGER) AS Meses
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        {where_str}
        GROUP BY l.nif
        ORDER BY {order_by}
        LIMIT ?;
    """
    params.append(limite)

    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)

    if not df.empty:
        df = df.sort_values(by="Num_Contratos", ascending=False).reset_index(drop=True)

    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_ranking_actividade_licitadores' ({criterio}, ID_Org={id_entidade}) -> {len(df)} filas en {duracion:.2f} ms")
    return df


# ==========================================
# FUNCIÓNS PARA FICHA DE ORGANISMOS
# ==========================================
@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo lista de organismos...")
def obter_lista_organismos(limite: int = 2000, termo: str = None) -> pd.DataFrame:
    """Devolve a lista de organismos contratantes con gasto acumulado. 
    Se limite=None, devolve tódolos organismos sen limitar."""
    where_clauses = []
    params = []

    if termo and termo.strip():
        where_clauses.append("UPPER(e.nome_entidade) LIKE ?")
        params.append(f"%{termo.strip().upper()}%")

    where_str = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    # Só engadimos 'LIMIT ?' á consulta SQL se limite ten un valor numérico
    limit_clause = ""
    if limite is not None:
        limit_clause = "LIMIT ?"
        params.append(int(limite))

    query = f"""
        SELECT 
            e.id_entidade, 
            e.nome_entidade,
            SUM(c.importe_eur) AS Total_Gasto_EUR
        FROM entidades e
        JOIN contratos c ON e.id_entidade = c.id_entidade
        {where_str}
        GROUP BY e.id_entidade
        ORDER BY Total_Gasto_EUR DESC
        {limit_clause};
    """
    
    with obter_conexion() as conn:
        return pd.read_sql_query(query, conn, params=params if params else None)


@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo top de licitadores...")
def obter_top_licitadores_organismo(id_entidade: int, limite: int = 100) -> pd.DataFrame:
    """Devolve o Top 100 de empresas adxudicatarias dun organismo concreto."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos,
            SUM(c.importe_eur) AS Total_Adxudicado_EUR,
            MAX(c.importe_eur) AS Maior_Contrato_EUR
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        WHERE c.id_entidade = ?
        GROUP BY l.nif
        ORDER BY Total_Adxudicado_EUR DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=(id_entidade, limite))
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_top_licitadores_organismo' (ID_Org={id_entidade}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df

@st.cache_data(ttl=3600, show_spinner=False)
def obter_cronoloxia_organismo(id_entidade: int) -> pd.DataFrame:
    """Devolve a evolución mensual do gasto total dun organismo."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            ano || '-' || printf('%02d', mes) AS Mes_Ano, 
            SUM(importe_eur) AS Gasto_Mensual,
            COUNT(id) AS Volume_Contratos
        FROM contratos
        WHERE id_entidade = ?
        GROUP BY ano, mes
        ORDER BY ano ASC, mes ASC;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=(id_entidade,))
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_cronoloxia_organismo' (ID_Org={id_entidade}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Analizando licitadores...")
def obter_top_licitadores_medio_organismo(id_entidade: int, limite: int = 100) -> pd.DataFrame:
    """Devolve o Top licitadores dun organismo ordenados polo importe medio por contrato."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos,
            SUM(c.importe_eur) AS Total_Adxudicado_EUR,
            MAX(c.importe_eur) AS Maior_Contrato_EUR,
            AVG(c.importe_eur) AS "Importe medio x contrato"
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        WHERE c.id_entidade = ?
        GROUP BY l.nif
        ORDER BY "Importe medio x contrato" DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=(id_entidade, limite))
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_top_licitadores_medio_organismo' (ID_Org={id_entidade}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo top de licitadores por contratos...")
def obter_top_licitadores_num_contratos_organismo(id_entidade: int, limite: int = 100) -> pd.DataFrame:
    """Devolve o Top licitadores dun organismo ordenados polo número total de contratos."""
    t_inicio = time.perf_counter()
    query = """
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos,
            SUM(c.importe_eur) AS Total_Adxudicado_EUR,
            MAX(c.importe_eur) AS Maior_Contrato_EUR,
            AVG(c.importe_eur) AS "Importe medio x contrato"
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        WHERE c.id_entidade = ?
        GROUP BY l.nif
        ORDER BY Num_Contratos DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=(id_entidade, limite))
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_top_licitadores_num_contratos_organismo' (ID_Org={id_entidade}) -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo listado de contratos...")
def obter_contratos_organismo_por_licitador(id_entidade: int, termo_licitador: str = None, limite: int = 1000) -> pd.DataFrame:
    """Devolve a lista detallada de contratos dous organismo, filtrados opcionalmente polo NIF ou nome do licitador."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["c.id_entidade = ?"]
    params = [id_entidade]
    
    if termo_licitador and len(termo_licitador.strip()) >= 3:
        where_clauses.append("(UPPER(l.nif) LIKE ? OR UPPER(l.nome_canonical) LIKE ?)")
        termo = f"%{termo_licitador.strip().upper()}%"
        params.extend([termo, termo])
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    query = f"""
        SELECT 
            c.data_publicacion AS Data,
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            c.obxecto AS Descricion,
            c.importe_eur AS Importe
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        {where_str}
        ORDER BY c.data_publicacion DESC, c.importe_eur DESC
        LIMIT ?;
    """
    params.append(limite)
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_contratos_organismo_por_licitador' (ID_Org={id_entidade}, Termo='{termo_licitador}') -> Devolveu {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Analizando licitadores...")
def buscar_licitadores_organismo(id_entidade: int, termo: str = None, limite: int = 100) -> pd.DataFrame:
    """Devolve os licitadores dun organismo concreto que coincidan co termo de busca ou o top por facturación."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["c.id_entidade = ?"]
    params = [id_entidade]
    
    if termo and len(termo.strip()) >= 3:
        where_clauses.append("(UPPER(l.nif) LIKE ? OR UPPER(l.nome_canonical) LIKE ?)")
        param_termo = f"%{termo.strip().upper()}%"
        params.extend([param_termo, param_termo])
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    query = f"""
        SELECT 
            l.nif AS NIF, 
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos,
            SUM(c.importe_eur) AS Total_EUR
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        {where_str}
        GROUP BY l.nif
        ORDER BY Total_EUR DESC
        LIMIT ?;
    """
    params.append(limite)
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'buscar_licitadores_organismo' (ID_Org={id_entidade}, termo='{termo}') -> {len(df)} resultados en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Recollendo obxectos de contratos, importes, licitador principal,...")
def obter_resumo_obxectos_organismo(id_entidade: int, termo: str = None) -> pd.DataFrame:
    """Devolve os obxectos de contrato dun organismo co seu total de contratos, importe total acumulado,
    licitador principal, a súa facturación e datas."""
    where_extra = ""
    params = [id_entidade, id_entidade]

    if termo and len(termo.strip()) >= 3:
        where_extra = " AND (UPPER(t.obxecto) LIKE ? OR UPPER(s.licitador) LIKE ?)"
        param_t = f"%{termo.strip().upper()}%"
        params.extend([param_t, param_t])

    query = f"""
        WITH stats_por_licitador AS (
            SELECT 
                c.obxecto,
                l.nome_canonical AS licitador,
                COUNT(*) AS cnt_licitador,
                SUM(c.importe_eur) AS fact_licitador,
                MIN(c.data_publicacion) AS min_data,
                MAX(c.data_publicacion) AS max_data,
                ROW_NUMBER() OVER (
                    PARTITION BY c.obxecto 
                    ORDER BY COUNT(*) DESC, MAX(c.data_publicacion) DESC
                ) as rn
            FROM contratos c
            JOIN licitadores l ON c.nif_licitador = l.nif
            WHERE c.obxecto IS NOT NULL 
              AND TRIM(c.obxecto) != '' 
              AND c.id_entidade = ?
            GROUP BY c.obxecto, c.nif_licitador
        ),
        totais_obxecto AS (
            SELECT 
                obxecto,
                COUNT(*) AS total_contratos,
                SUM(importe_eur) AS total_facturacion
            FROM contratos
            WHERE obxecto IS NOT NULL 
              AND TRIM(obxecto) != '' 
              AND id_entidade = ?
            GROUP BY obxecto
        )
        SELECT 
            t.obxecto AS "Obxecto do contrato",
            t.total_contratos AS "Total contratos",
            COALESCE(t.total_facturacion, 0.0) AS "Importe Total",
            s.licitador AS "Top Licitador",
            s.cnt_licitador AS "Contratos Top Licitador",
            COALESCE(s.fact_licitador, 0.0) AS "Importe Top Licitador",
            s.min_data AS "Primeiro Contrato",
            s.max_data AS "Último Contrato"
        FROM totais_obxecto t
        JOIN stats_por_licitador s ON t.obxecto = s.obxecto AND s.rn = 1
        WHERE 1=1 {where_extra}
        ORDER BY t.total_contratos DESC, t.total_facturacion DESC;
    """
    with obter_conexion() as conn:
        return pd.read_sql_query(query, conn, params=params)
    

# ==========================================
# BUSCA HÍBRIDA: TEXTO (FTS5) OU IMPORTE NUMÉRICO
# ==========================================
@st.cache_data(ttl=3600, show_spinner=False)
def limpar_e_traducir_busca(termo_usuario: str) -> str:
    """Converte expresións en linguaxe natural a operadores FTS5 transparentemente,
    soportando frases entre comiñas para procuras literais exactas."""
    if not termo_usuario:
        return ""
    termo = termo_usuario.strip()

    # Se o usuario pon entrecomiñado explícito, preservase a frase literal para FTS5
    if termo.startswith('"') and termo.endswith('"'):
        conteudo = termo[1:-1]
        conteudo_limpo = re.sub(r'[^\w\s]', ' ', conteudo)
        conteudo_limpo = " ".join(conteudo_limpo.split())
        return f'"{conteudo_limpo}"'

    # Traducións básicas de operadores en linguaxe natural
    termo = re.sub(r'\b(ou)\b', 'OR', termo, flags=re.IGNORECASE)
    termo = re.sub(r'\b(pero non|excepto|salvo)\b', 'NOT', termo, flags=re.IGNORECASE)
    termo = re.sub(r'!(?=\w)', 'NOT ', termo)
    
    # As comas xa NON converten en 'OR'; substitúense por espazos para exixir tódolos termos (AND)
    termo = termo.replace(',', ' ')
    
    return termo


@st.cache_data(ttl=3600, show_spinner="🔎 Executando a busca na base de datos...")
def buscar_contratos_por_texto(termo_busca: str, limite: int = 200) -> pd.DataFrame:
    """Detecta se se busca por NIF, ID de contrato, importe numérico exacto ou texto libre en FTS5."""
    termo = termo_busca.strip()
    if not termo:
        return pd.DataFrame()

    t_inicio = time.perf_counter()
    termo_upper = termo.upper()

    # 1. COMPROBACIÓN DIRECTA POR NIF DE LICITADOR (Ex: 77403247J, B12345678, A8002...)
    query_nif = """
        SELECT 
            c.id AS ID,
            c.data_publicacion AS Data,
            c.nif_licitador AS NIF,
            l.nome_canonical AS Adxudicatario,
            e.nome_entidade AS Organismo,
            c.obxecto AS Descricion,
            c.importe_eur AS Importe
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        JOIN entidades e ON c.id_entidade = e.id_entidade
        WHERE UPPER(c.nif_licitador) = ? OR UPPER(c.nif_licitador) LIKE ?
        ORDER BY (UPPER(c.nif_licitador) = ?) DESC, c.data_publicacion DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        df_nif = pd.read_sql_query(query_nif, conn, params=(termo_upper, f"%{termo_upper}%", termo_upper, limite))
        if not df_nif.empty:
            duracion = (time.perf_counter() - t_inicio) * 1000
            logging.info(f"🔎 [SQL NIF] Termo '{termo_upper}' -> {len(df_nif)} resultados en {duracion:.2f} ms")
            return df_nif

    # 2. COMPROBACIÓN DIRECTA SE É UN ID DE CONTRATO NÚMERICO OU IMPORTE ENTEIRO (Ex: 1174066)
    if termo.isdigit():
        val_num = int(termo)
        query_id = """
            SELECT 
                c.id AS ID,
                c.data_publicacion AS Data,
                c.nif_licitador AS NIF,
                l.nome_canonical AS Adxudicatario,
                e.nome_entidade AS Organismo,
                c.obxecto AS Descricion,
                c.importe_eur AS Importe
            FROM contratos c
            JOIN licitadores l ON c.nif_licitador = l.nif
            JOIN entidades e ON c.id_entidade = e.id_entidade
            WHERE c.id = ? OR ROUND(c.importe_eur, 2) = ROUND(?, 2)
            ORDER BY (c.id = ?) DESC, c.data_publicacion DESC
            LIMIT ?;
        """
        with obter_conexion() as conn:
            df_id = pd.read_sql_query(query_id, conn, params=(val_num, float(val_num), val_num, limite))
            if not df_id.empty:
                duracion = (time.perf_counter() - t_inicio) * 1000
                logging.info(f"🔎 [SQL ID/Numérico] Termo '{val_num}' -> {len(df_id)} resultados en {duracion:.2f} ms")
                return df_id

    # 3. PARSEO NUMÉRICO CON DECIMAIS / FORMATO DE MOEDA (Ex: 11737.00, 14.999,99 €)
    s_limpa = re.sub(r'[^\d.,]', '', termo)
    importe_val = None
    if s_limpa and ('.' in s_limpa or ',' in s_limpa or '€' in termo or 'EUR' in termo_upper):
        try:
            if '.' in s_limpa and ',' in s_limpa:
                s_limpa = s_limpa.replace('.', '').replace(',', '.')
            elif ',' in s_limpa:
                s_limpa = s_limpa.replace(',', '.')
            importe_val = float(s_limpa)
        except ValueError:
            importe_val = None

    if importe_val is not None:
        query_num = """
            SELECT 
                c.id AS ID,
                c.data_publicacion AS Data,
                c.nif_licitador AS NIF,
                l.nome_canonical AS Adxudicatario,
                e.nome_entidade AS Organismo,
                c.obxecto AS Descricion,
                c.importe_eur AS Importe
            FROM contratos c
            JOIN licitadores l ON c.nif_licitador = l.nif
            JOIN entidades e ON c.id_entidade = e.id_entidade
            WHERE ROUND(c.importe_eur, 2) = ROUND(?, 2)
            ORDER BY c.data_publicacion DESC
            LIMIT ?;
        """
        with obter_conexion() as conn:
            df_num = pd.read_sql_query(query_num, conn, params=(importe_val, limite))
            if not df_num.empty:
                duracion = (time.perf_counter() - t_inicio) * 1000
                logging.info(f"🔎 [SQL Numérico] Importe exacto {importe_val} € -> {len(df_num)} resultados en {duracion:.2f} ms")
                return df_num

    # 4. BUSCA EN FTS5 OPTIMIZADA POR TEXTO LIBRE (Obxecto, Organismo, Licitador)
    termo_traducido = limpar_e_traducir_busca(termo)
    
    if termo_traducido.startswith('"') and termo_traducido.endswith('"'):
        termo_fts_seguro = termo_traducido
    else:
        termo_fts_seguro = re.sub(r'[^\w\s"*-]', ' ', termo_traducido)
    
    query_fts = """
        SELECT 
            c.id AS ID,
            c.data_publicacion AS Data,
            c.nif_licitador AS NIF,
            l.nome_canonical AS Adxudicatario,
            e.nome_entidade AS Organismo,
            c.obxecto AS Descricion,
            c.importe_eur AS Importe
        FROM contratos_fts fts
        JOIN contratos c ON fts.rowid = c.id
        JOIN licitadores l ON c.nif_licitador = l.nif
        JOIN entidades e ON c.id_entidade = e.id_entidade
        WHERE contratos_fts MATCH ?
        ORDER BY c.data_publicacion DESC, c.id DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        try:
            df_fts = pd.read_sql_query(query_fts, conn, params=(termo_fts_seguro, limite))
            duracion = (time.perf_counter() - t_inicio) * 1000
            logging.info(f"🔎 [SQL FTS5] Termo: '{termo_fts_seguro}' -> {len(df_fts)} resultados en {duracion:.2f} ms")
            return df_fts
        except Exception as e:
            logging.error(f"❌ [SQL FTS5] Erro na busca con '{termo_fts_seguro}': {e}")
            return pd.DataFrame()


# ==========================================
# DETECCIÓN DE ANOMALÍAS E FRACCIONAMENTO
# ==========================================
@st.cache_data(ttl=3600, show_spinner="⏳ Analizando patróns temporais e posibles alertas de fraccionamento...")
def obter_alertas_fraccionamento(
    min_contratos: int = 3, 
    min_acumulado_eur: float = 15000.0, 
    max_dias: int = 365, 
    id_entidade: int = None, 
    limite: int = 100
) -> pd.DataFrame:
    """Detecta casos sospeitosos de fraccionamento (mesmo organismo e licitador nunha xanela temporal)."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["c.data_publicacion IS NOT NULL", "c.data_publicacion != ''"]
    params = []
    
    if id_entidade is not None:
        where_clauses.append("c.id_entidade = ?")
        params.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    query = f"""
        SELECT 
            e.id_entidade,
            e.nome_entidade AS Organismo,
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos,
            SUM(c.importe_eur) AS Total_Adxudicado_EUR,
            AVG(c.importe_eur) AS Importe_Medio_EUR,
            MAX(c.importe_eur) AS Maior_Contrato_EUR,
            MIN(c.data_publicacion) AS Data_Inicio,
            MAX(c.data_publicacion) AS Data_Fin,
            CAST(ROUND(julianday(MAX(c.data_publicacion)) - julianday(MIN(c.data_publicacion))) AS INTEGER) AS Dias_Intervalo
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        JOIN licitadores l ON c.nif_licitador = l.nif
        {where_str}
        GROUP BY c.id_entidade, c.nif_licitador
        HAVING COUNT(c.id) >= ? 
           AND SUM(c.importe_eur) >= ? 
           AND (julianday(MAX(c.data_publicacion)) - julianday(MIN(c.data_publicacion))) <= ?
        ORDER BY Total_Adxudicado_EUR DESC
        LIMIT ?;
    """
    params.extend([min_contratos, min_acumulado_eur, max_dias, limite])
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_alertas_fraccionamento' -> {len(df)} alertas atopadas en {duracion:.2f} ms")
    return df

@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo contratos próximos a límites definidos...")
def obter_contratos_limite_atipico(
    min_eur: float = 14000.0, 
    max_eur: float = 14999.99, 
    id_entidade: int = None, 
    limite: int = None
) -> pd.DataFrame:
    """Devolve contratos adxudicados cun importe moi próximo ao límite legal do contrato menor."""
    t_inicio = time.perf_counter()
    
    where_clauses = ["c.importe_eur >= ?", "c.importe_eur <= ?"]
    params = [min_eur, max_eur]
    
    if id_entidade is not None:
        where_clauses.append("c.id_entidade = ?")
        params.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_clauses)
    
    limit_clause = ""
    if limite is not None:
        limit_clause = "LIMIT ?"
        params.append(int(limite))
    
    query = f"""
        SELECT 
            c.data_publicacion AS Data,
            e.nome_entidade AS Organismo,
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            c.obxecto AS Descricion,
            c.importe_eur AS Importe
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        JOIN licitadores l ON c.nif_licitador = l.nif
        {where_str}
        ORDER BY c.importe_eur DESC, c.data_publicacion DESC
        {limit_clause};
    """
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_contratos_limite_atipico' -> {len(df)} resultados en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Obtendo ranking de dependencia...")
def obter_ranking_dependencia_licitadores(
    limite: int = None, 
    id_entidade: int = None, 
    pct_min: float = 50.0, 
    pct_max: float = 100.0, 
    min_contratos: int = 2
) -> pd.DataFrame:
    """Top licitadores ordenados por dependencia pública filtrando por un rango de porcentaxe (% min - % max)."""
    t_inicio = time.perf_counter()
    
    where_c = ["c.nif_licitador IS NOT NULL", "c.nif_licitador != ''"]
    params_c = []
    
    if id_entidade is not None:
        where_c.append("c.id_entidade = ?")
        params_c.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_c)
    
    p_min = min(float(pct_min), float(pct_max))
    p_max = max(float(pct_min), float(pct_max))
    
    limit_clause = "LIMIT ?" if limite is not None else ""
    
    query = f"""
        WITH total_lic AS (
            SELECT nif_licitador, SUM(importe_eur) AS total_global_eur, COUNT(id) AS cnt_global
            FROM contratos
            GROUP BY nif_licitador
        ),
        org_lic AS (
            SELECT 
                c.nif_licitador,
                c.id_entidade,
                e.nome_entidade AS Organismo_Filtrado,
                SUM(c.importe_eur) AS total_org_eur,
                COUNT(c.id) AS cnt_org
            FROM contratos c
            JOIN entidades e ON c.id_entidade = e.id_entidade
            {where_str}
            GROUP BY c.nif_licitador, c.id_entidade
        )
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            ol.Organismo_Filtrado AS Organismo,
            ol.cnt_org AS Num_Contratos_Org,
            tl.cnt_global AS Num_Contratos_Total,
            ol.total_org_eur AS Facturacion_Org_EUR,
            tl.total_global_eur AS Facturacion_Total_EUR,
            ROUND((ol.total_org_eur * 100.0 / tl.total_global_eur), 1) AS Pct_Dependencia
        FROM org_lic ol
        JOIN total_lic tl ON ol.nif_licitador = tl.nif_licitador
        JOIN licitadores l ON ol.nif_licitador = l.nif
        WHERE tl.cnt_global >= ?
          AND (ol.total_org_eur * 100.0 / tl.total_global_eur) BETWEEN ? AND ?
        ORDER BY Pct_Dependencia DESC, Facturacion_Org_EUR DESC
        {limit_clause};
    """
    params = params_c + [min_contratos, p_min, p_max]
    if limite is not None:
        params.append(int(limite))
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_ranking_dependencia_licitadores' ({p_min}% - {p_max}%) -> {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="⏳ Analizando a dependencia económica de tódolos organismos...")
def obter_analise_dependencia_organismos(
    pct_empresa_dep: float = 90.0, 
    limite: int = None
) -> pd.DataFrame:
    """Calcula a concentración de contratos dos organismos en función do % de dependencia das empresas."""
    t_inicio = time.perf_counter()
    
    limit_clause = ""
    params = [pct_empresa_dep, pct_empresa_dep, pct_empresa_dep, pct_empresa_dep]
    if limite is not None:
        limit_clause = "LIMIT ?"
        params.append(int(limite))

    query = f"""
        WITH total_lic AS (
            SELECT nif_licitador, SUM(importe_eur) AS total_global_eur
            FROM contratos
            GROUP BY nif_licitador
        ),
        org_lic AS (
            SELECT 
                c.id_entidade,
                c.nif_licitador,
                SUM(c.importe_eur) AS total_org_eur,
                COUNT(c.id) AS cnt_org
            FROM contratos c
            GROUP BY c.id_entidade, c.nif_licitador
        ),
        dep_calc AS (
            SELECT 
                ol.id_entidade,
                ol.nif_licitador,
                ol.cnt_org,
                (ol.total_org_eur * 100.0 / tl.total_global_eur) AS pct_dep
            FROM org_lic ol
            JOIN total_lic tl ON ol.nif_licitador = tl.nif_licitador
        )
        SELECT 
            e.nome_entidade AS Organismo,
            COUNT(d.nif_licitador) AS Total_Licitadores,
            SUM(CASE WHEN d.pct_dep >= ? THEN 1 ELSE 0 END) AS Num_Licitadores_Alta_Dep,
            ROUND(AVG(CASE WHEN d.pct_dep >= ? THEN 100.0 ELSE 0.0 END), 1) AS Pct_Licitadores_Alta_Dep,
            ROUND(AVG(CASE WHEN d.pct_dep < ? AND d.pct_dep >= 25.0 THEN 100.0 ELSE 0.0 END), 1) AS Pct_Licitadores_Media_Dep,
            ROUND(AVG(CASE WHEN d.pct_dep < 25.0 THEN 100.0 ELSE 0.0 END), 1) AS Pct_Licitadores_Baixa_Dep,
            ROUND(SUM(CASE WHEN d.pct_dep >= ? THEN d.cnt_org ELSE 0 END) * 100.0 / SUM(d.cnt_org), 1) AS Pct_Contratos_Alta_Dep
        FROM dep_calc d
        JOIN entidades e ON d.id_entidade = e.id_entidade
        GROUP BY e.id_entidade
        HAVING Total_Licitadores >= 1
        ORDER BY Num_Licitadores_Alta_Dep DESC, Total_Licitadores DESC
        {limit_clause};
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_analise_dependencia_organismos' -> {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="📊 Calculando os índices de dependencia económica dos provedores...")
def obter_clientes_mais_dependentes(
    min_contratos: int = 3, 
    limite: int = 100,
    id_entidade: int = None,
    termo_org: str = None
) -> pd.DataFrame:
    """Táboa cos licitadores/clientes con maior índice de dependencia pública e o seu organismo principal."""
    t_inicio = time.perf_counter()
    
    where_extra = ""
    params = [min_contratos]

    if id_entidade is not None:
        where_extra += " AND o.id_entidade = ?"
        params.append(id_entidade)
    elif termo_org and len(termo_org.strip()) >= 3:
        where_extra += " AND UPPER(o.Organismo_Principal) LIKE ?"
        params.append(f"%{termo_org.strip().upper()}%")

    params.append(limite)
    
    query = f"""
        WITH org_rank AS (
            SELECT 
                c.nif_licitador,
                c.id_entidade,
                e.nome_entidade AS Organismo_Principal,
                SUM(c.importe_eur) AS fact_org,
                COUNT(c.id) AS cnt_org,
                ROW_NUMBER() OVER(PARTITION BY c.nif_licitador ORDER BY SUM(c.importe_eur) DESC) as rn
            FROM contratos c
            JOIN entidades e ON c.id_entidade = e.id_entidade
            GROUP BY c.nif_licitador, c.id_entidade
        ),
        total_lic AS (
            SELECT nif_licitador, SUM(importe_eur) AS fact_total, COUNT(id) AS cnt_total
            FROM contratos
            GROUP BY nif_licitador
        )
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            o.Organismo_Principal,
            tl.cnt_total AS Num_Contratos_Totais,
            o.cnt_org AS Num_Contratos_Organismo,
            o.fact_org AS Facturacion_Organismo_EUR,
            tl.fact_total AS Facturacion_Total_EUR,
            ROUND((o.fact_org * 100.0 / tl.fact_total), 1) AS Pct_Dependencia
        FROM org_rank o
        JOIN total_lic tl ON o.nif_licitador = tl.nif_licitador
        JOIN licitadores l ON o.nif_licitador = l.nif
        WHERE o.rn = 1 AND tl.cnt_total >= ? {where_extra}
        ORDER BY Pct_Dependencia DESC, Facturacion_Total_EUR DESC
        LIMIT ?;
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_clientes_mais_dependentes' -> {len(df)} filas en {duracion:.2f} ms")
    return df


@st.cache_data(ttl=3600, show_spinner="🔍 Identificando NIFs atípicos, curtos e comunitarios en toda a BD...")
def obter_nifs_con_incidencias(limite: int = None) -> pd.DataFrame:
    """Detección de NIFs con incidencias (curtos, estranxeiros ou formatos atípicos) e o organismo máis contratado."""
    t_inicio = time.perf_counter()
    
    limit_clause = ""
    params = []
    if limite is not None:
        limit_clause = "LIMIT ?"
        params.append(int(limite))

    query = f"""
        WITH top_org AS (
            SELECT 
                c.nif_licitador,
                e.nome_entidade AS Organismo_Mais_Contratado,
                COUNT(c.id) AS cnt_org,
                ROW_NUMBER() OVER(PARTITION BY c.nif_licitador ORDER BY COUNT(c.id) DESC, SUM(c.importe_eur) DESC) as rn
            FROM contratos c
            JOIN entidades e ON c.id_entidade = e.id_entidade
            GROUP BY c.nif_licitador, c.id_entidade
        )
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos,
            SUM(c.importe_eur) AS Facturacion_Total_EUR,
            t.Organismo_Mais_Contratado
        FROM licitadores l
        JOIN contratos c ON l.nif = c.nif_licitador
        LEFT JOIN top_org t ON l.nif = t.nif_licitador AND t.rn = 1
        WHERE l.nif IS NULL 
           OR TRIM(l.nif) = '' 
           OR LENGTH(TRIM(l.nif)) < 8 
           OR LENGTH(TRIM(l.nif)) > 9
           OR UPPER(SUBSTR(TRIM(l.nif), 1, 2)) IN ('BE','FR','DE','NL','IT','PT','GB','LU','IE','AT','DK','SE','FI','PL','CZ')
           OR UPPER(TRIM(l.nif)) LIKE 'BCE%'
        GROUP BY l.nif
        ORDER BY Num_Contratos DESC, Facturacion_Total_EUR DESC
        {limit_clause};
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params if params else None)
        
    if df.empty:
        return pd.DataFrame()

    prefixos_ue = ('BE', 'FR', 'DE', 'NL', 'IT', 'PT', 'GB', 'LU', 'IE', 'AT', 'DK', 'SE', 'FI', 'PL', 'CZ', 'BCE')
    
    incidencias = []
    for _, row in df.iterrows():
        nif_raw = row['NIF']
        nif_str = str(nif_raw).strip().upper() if nif_raw and str(nif_raw).lower() != 'none' else ""
        
        if not nif_str or nif_str == 'NAN':
            tipo_incidencia = "NIF Ausente / Valeiro"
        elif nif_str.startswith(prefixos_ue) or len(nif_str) > 9:
            tipo_incidencia = "NIF Estranxeiro / Comunitario"
        elif len(nif_str) < 8:
            tipo_incidencia = "NIF Curto (< 8 caracteres)"
        else:
            tipo_incidencia = "Formato Atípico / Caracteres especiais"
            
        incidencias.append({
            "NIF": nif_str,
            "Licitador": row['Licitador'],
            "Num_Contratos": row['Num_Contratos'],
            "Facturacion_Total_EUR": row['Facturacion_Total_EUR'],
            "Organismo_Mais_Contratado": row['Organismo_Mais_Contratado'],
            "Incidencia_NIF": tipo_incidencia
        })
            
    df_res = pd.DataFrame(incidencias)

    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL/Python] 'obter_nifs_con_incidencias' -> {len(df_res)} incidencias en {duracion:.2f} ms")
    return df_res


@st.cache_data(ttl=3600, show_spinner="🔄 Analizando a frecuencia de contratación e meses activos dos licitadores...")
def obter_clientes_mais_recorrentes(limite: int = 100, id_entidade: int = None) -> pd.DataFrame:
    """Táboa cos licitadores máis recorrentes (contratos/ano e contratos/mes) e o organismo no que máis recorren."""
    t_inicio = time.perf_counter()
    
    where_c = ["c.nif_licitador IS NOT NULL", "c.ano IS NOT NULL"]
    params_c = []
    if id_entidade is not None:
        where_c.append("c.id_entidade = ?")
        params_c.append(id_entidade)
        
    where_str = "WHERE " + " AND ".join(where_c)
    
    query = f"""
        WITH org_top AS (
            SELECT 
                c.nif_licitador,
                e.nome_entidade AS Organismo_Recorrente,
                COUNT(c.id) AS cnt_org,
                ROW_NUMBER() OVER(PARTITION BY c.nif_licitador ORDER BY COUNT(c.id) DESC, SUM(c.importe_eur) DESC) as rn
            FROM contratos c
            JOIN entidades e ON c.id_entidade = e.id_entidade
            GROUP BY c.nif_licitador, c.id_entidade
        )
        SELECT 
            l.nif AS NIF,
            l.nome_canonical AS Licitador,
            COUNT(c.id) AS Num_Contratos_Totais,
            COUNT(DISTINCT c.ano) AS Anos_Activos,
            COUNT(DISTINCT (c.ano || '-' || printf('%02d', c.mes))) AS Meses_Activos,
            SUM(c.importe_eur) AS Facturacion_Total_EUR,
            ot.Organismo_Recorrente
        FROM contratos c
        JOIN licitadores l ON c.nif_licitador = l.nif
        LEFT JOIN org_top ot ON l.nif = ot.nif_licitador AND ot.rn = 1
        {where_str}
        GROUP BY l.nif
        HAVING Num_Contratos_Totais >= 3
        ORDER BY Num_Contratos_Totais DESC, Facturacion_Total_EUR DESC
        LIMIT ?;
    """
    params = params_c + [limite]
    
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
        
    if not df.empty:
        df['Contratos_Por_Ano'] = (df['Num_Contratos_Totais'] / df['Anos_Activos'].clip(lower=1)).round(1)
        df['Contratos_Por_Mes'] = (df['Num_Contratos_Totais'] / df['Meses_Activos'].clip(lower=1)).round(1)

    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_clientes_mais_recorrentes' -> {len(df)} filas en {duracion:.2f} ms")
    return df



# ==========================================
# INFO BD
# ==========================================
@st.cache_data(ttl=3600, show_spinner=False)
def obter_resumo_base_datos():
    """Devolve as estatísticas globais da base de datos para a caixa resumo do sidebar."""
    with obter_conexion() as conn:
        cur = conn.cursor()
        
        # Total contratos
        cur.execute("SELECT COUNT(*) FROM contratos;")
        total_contratos = cur.fetchone()[0] or 0

        # Total organismos / entidades
        cur.execute("SELECT COUNT(DISTINCT id_entidade) FROM contratos;")
        total_entidades = cur.fetchone()[0] or 0

        # Total licitadores únicos
        cur.execute("SELECT COUNT(DISTINCT nif_licitador) FROM contratos;")
        total_licitadores = cur.fetchone()[0] or 0

        # Rango de datas dos contratos (corrixido a 'data_publicacion')
        try:
            cur.execute("""
                SELECT MIN(data_publicacion), MAX(data_publicacion) 
                FROM contratos 
                WHERE data_publicacion IS NOT NULL AND data_publicacion != '';
            """)
            r_datas = cur.fetchone()
            primeiro_contrato = r_datas[0] if r_datas and r_datas[0] else "N/A"
            ultimo_contrato = r_datas[1] if r_datas and r_datas[1] else "N/A"
        except Exception as e:
            logging.error(f"Erro ao obter rango de datas: {e}")
            primeiro_contrato, ultimo_contrato = "N/A", "N/A"

        return {
            "total_contratos": total_contratos,
            "total_entidades": total_entidades,
            "total_licitadores": total_licitadores,
            "primeiro_contrato": primeiro_contrato,
            "ultimo_contrato": ultimo_contrato
        }

@st.cache_data(ttl=3600, show_spinner="🔎 Calculando fraccionamentos...")
def obter_contratos_cluster_fraccionamento(
    nif: str, 
    id_entidade: int, 
    data_inicio: str = None, 
    data_fin: str = None
) -> pd.DataFrame:
    """Devolve tódolos contratos exactos que forman un cluster sospeitoso de fraccionamento."""
    where_clauses = ["c.nif_licitador = ?", "c.id_entidade = ?"]
    params = [str(nif), int(id_entidade)]

    if data_inicio and data_fin:
        where_clauses.append("c.data_publicacion >= ? AND c.data_publicacion <= ?")
        params.extend([str(data_inicio), str(data_fin)])

    where_str = "WHERE " + " AND ".join(where_clauses)

    query = f"""
        SELECT 
            c.data_publicacion AS Data,
            e.nome_entidade AS Organismo,
            l.nome_canonical AS Adxudicatario,
            c.obxecto AS Descricion,
            c.importe_eur AS Importe
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        JOIN licitadores l ON c.nif_licitador = l.nif
        {where_str}
        ORDER BY c.data_publicacion DESC, c.importe_eur DESC;
    """
    with obter_conexion() as conn:
        return pd.read_sql_query(query, conn, params=params)


@st.cache_data(ttl=3600, show_spinner="⏳ Calculando a táboa de dependencia media por organismo...")
def obter_resumo_dependencia_global_organismos(
    pct_alta: float = 95.0, 
    pct_baixa: float = 50.0, 
    limite: int = None
) -> pd.DataFrame:
    """Devolve a táboa global cos indicadores estatísticos de dependencia, recontos e % relativas de empresas segundo os limiares alta/baixa."""
    t_inicio = time.perf_counter()
    
    limit_clause = ""
    params = [pct_alta, pct_alta, pct_baixa, pct_baixa]
    if limite is not None:
        limit_clause = "LIMIT ?"
        params.append(int(limite))

    query = f"""
        WITH total_lic AS (
            SELECT nif_licitador, SUM(importe_eur) AS total_global_eur
            FROM contratos
            GROUP BY nif_licitador
        ),
        org_lic AS (
            SELECT 
                c.id_entidade,
                c.nif_licitador,
                SUM(c.importe_eur) AS total_org_eur
            FROM contratos c
            GROUP BY c.id_entidade, c.nif_licitador
        ),
        dep_calc AS (
            SELECT 
                ol.id_entidade,
                ol.nif_licitador,
                ROUND((ol.total_org_eur * 100.0 / NULLIF(tl.total_global_eur, 0)), 1) AS pct_dep
            FROM org_lic ol
            JOIN total_lic tl ON ol.nif_licitador = tl.nif_licitador
        )
        SELECT 
            e.nome_entidade AS Organismo,
            COUNT(d.nif_licitador) AS "Nº Empresas Total",
            ROUND(AVG(d.pct_dep), 1) AS "Dependencia Media (%)",
            SUM(CASE WHEN d.pct_dep >= ? THEN 1 ELSE 0 END) AS "Nº Emp. Alta Dep.",
            ROUND(SUM(CASE WHEN d.pct_dep >= ? THEN 100.0 ELSE 0.0 END) / COUNT(d.nif_licitador), 1) AS "Pct Emp. Alta Dep.",
            SUM(CASE WHEN d.pct_dep <= ? THEN 1 ELSE 0 END) AS "Nº Emp. Baixa Dep.",
            ROUND(SUM(CASE WHEN d.pct_dep <= ? THEN 100.0 ELSE 0.0 END) / COUNT(d.nif_licitador), 1) AS "Pct Emp. Baixa Dep."
        FROM dep_calc d
        JOIN entidades e ON d.id_entidade = e.id_entidade
        GROUP BY e.id_entidade
        ORDER BY "Dependencia Media (%)" DESC, "Nº Empresas Total" DESC
        {limit_clause};
    """
    with obter_conexion() as conn:
        df = pd.read_sql_query(query, conn, params=params)
        
    duracion = (time.perf_counter() - t_inicio) * 1000
    logging.info(f"📊 [SQL] 'obter_resumo_dependencia_global_organismos' (alta>={pct_alta}%, baixa<={pct_baixa}%) -> {len(df)} filas en {duracion:.2f} ms")
    return df


# ==============================================================================
# FUNCIÓNS PARA A AUDITORÍA AVANZADA (tab_incidencias_avanzadas.py)
# ==============================================================================

@st.cache_data(ttl=3600, show_spinner="🔄 Obtendo porcentaxes de gasto acumulado por meses...")
def obter_distribucion_gasto_mensual_global(mes_destacado: int = 12, id_entidade: int = None):
    """Obtén a porcentaxe de gasto acumulado por cada un dos 12 meses do ano."""
    conn = obter_conexion()
    params = []
    where_clause = "WHERE c.mes IS NOT NULL AND c.mes >= 1 AND c.mes <= 12 AND c.importe_eur > 0"
    
    if id_entidade is not None:
        where_clause += " AND c.id_entidade = ?"
        params.append(id_entidade)

    query = f"""
        SELECT 
            c.mes AS Mes,
            SUM(c.importe_eur) AS Total_Gasto,
            COUNT(c.id) AS Total_Contratos
        FROM contratos c
        {where_clause}
        GROUP BY c.mes
        ORDER BY c.mes;
    """
    df = pd.read_sql_query(query, conn, params=params)
    if not df.empty:
        total_global = df['Total_Gasto'].sum()
        df['Porcentaxe_Gasto'] = (df['Total_Gasto'] / total_global) * 100.0 if total_global > 0 else 0.0
        meses_nomes = {1: "Xan", 2: "Feb", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Xuñ", 7: "Xull", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dec"}
        df['Mes_Nome'] = df['Mes'].map(meses_nomes)
        df['E_Destacado'] = df['Mes'] == int(mes_destacado)
    return df


@st.cache_data(ttl=3600, show_spinner="🔄 Obtendo picos de gasto por mes...")
def obter_organismos_pico_mensual(mes_pico: int = 12, min_pct: float = 0.0, limite: int = None):
    """Detecta a concentración de gasto nun mes específico para tódolos organismos."""
    conn = obter_conexion()
    limit_clause = "LIMIT ?" if limite is not None else ""
    params = [mes_pico, mes_pico, mes_pico, min_pct, mes_pico]
    if limite is not None:
        params.append(int(limite))

    query = f"""
        SELECT 
            e.nome_entidade AS Organismo,
            SUM(CASE WHEN c.mes = ? THEN c.importe_eur ELSE 0 END) AS Gasto_Pico_EUR,
            SUM(c.importe_eur) AS Gasto_Total_Ano_EUR,
            COUNT(CASE WHEN c.mes = ? THEN c.id END) AS Contratos_Pico,
            COUNT(c.id) AS Contratos_Totais
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        WHERE c.mes IS NOT NULL AND c.importe_eur > 0
        GROUP BY e.id_entidade
        HAVING Gasto_Total_Ano_EUR > 0 
           AND (SUM(CASE WHEN c.mes = ? THEN c.importe_eur ELSE 0 END) * 100.0 / SUM(c.importe_eur)) >= ?
        ORDER BY (SUM(CASE WHEN c.mes = ? THEN c.importe_eur ELSE 0 END) * 100.0 / SUM(c.importe_eur)) DESC
        {limit_clause};
    """
    df = pd.read_sql_query(query, conn, params=params)
    if not df.empty:
        df['Pct_Gasto_Pico'] = (df['Gasto_Pico_EUR'] / df['Gasto_Total_Ano_EUR']) * 100.0
    return df


@st.cache_data(ttl=3600, show_spinner="🔄 Consultando liña temporal cronolóxica...")
def obter_distribucion_gasto_cronoloxico(ano_inicio: int, mes_inicio: int, ano_fin: int, mes_fin: int, mes_destacado: int = 5, id_entidade: int = None):
    """Obtén a evolución mensual cronolóxica (ex: 2023-01 ata 2027-03) destacando os meses escollidos."""
    conn = obter_conexion()
    params = []
    
    val_inicio = ano_inicio * 100 + mes_inicio
    val_fin = ano_fin * 100 + mes_fin
    
    where_clause = "WHERE c.ano IS NOT NULL AND c.mes IS NOT NULL AND c.importe_eur > 0"
    where_clause += " AND (c.ano * 100 + c.mes) >= ? AND (c.ano * 100 + c.mes) <= ?"
    params.extend([val_inicio, val_fin])
    
    if id_entidade is not None:
        where_clause += " AND c.id_entidade = ?"
        params.append(id_entidade)

    query = f"""
        SELECT 
            c.ano AS Ano,
            c.mes AS Mes,
            (c.ano || '-' || printf('%02d', c.mes)) AS Ano_Mes,
            SUM(c.importe_eur) AS Total_Gasto,
            COUNT(c.id) AS Total_Contratos
        FROM contratos c
        {where_clause}
        GROUP BY c.ano, c.mes
        ORDER BY c.ano, c.mes;
    """
    df = pd.read_sql_query(query, conn, params=params)
    if not df.empty:
        total_periodo = df['Total_Gasto'].sum()
        df['Porcentaxe_Gasto'] = (df['Total_Gasto'] / total_periodo) * 100.0 if total_periodo > 0 else 0.0
        df['E_Destacado'] = df['Mes'] == int(mes_destacado)
    return df


@st.cache_data(ttl=3600, show_spinner="🔄 Calculando concentración por rango de datas...")
def obter_organismos_pico_rango_temporal(ano_inicio: int, mes_inicio: int, ano_fin: int, mes_fin: int, mes_pico: int = 5, min_pct: float = 0.0, limite: int = None):
    """Calcula a concentración do mes escollido sobre o orzamento total executado dentro do rango de datas exacto."""
    conn = obter_conexion()
    
    val_inicio = ano_inicio * 100 + mes_inicio
    val_fin = ano_fin * 100 + mes_fin
    
    limit_clause = "LIMIT ?" if limite is not None else ""
    params = [mes_pico, mes_pico, val_inicio, val_fin, min_pct]
    if limite is not None:
        params.append(int(limite))

    query = f"""
        SELECT 
            e.nome_entidade AS Organismo,
            SUM(CASE WHEN c.mes = ? THEN c.importe_eur ELSE 0 END) AS Gasto_Pico_EUR,
            SUM(c.importe_eur) AS Gasto_Total_Periodo_EUR,
            COUNT(CASE WHEN c.mes = ? THEN c.id END) AS Contratos_Pico,
            COUNT(c.id) AS Contratos_Totais_Periodo
        FROM contratos c
        JOIN entidades e ON c.id_entidade = e.id_entidade
        WHERE c.ano IS NOT NULL AND c.mes IS NOT NULL AND c.importe_eur > 0
          AND (c.ano * 100 + c.mes) >= ? AND (c.ano * 100 + c.mes) <= ?
        GROUP BY e.id_entidade
        HAVING Gasto_Total_Periodo_EUR > 0 
           AND (Gasto_Pico_EUR * 100.0 / Gasto_Total_Periodo_EUR) >= ?
        ORDER BY (Gasto_Pico_EUR * 100.0 / Gasto_Total_Periodo_EUR) DESC
        {limit_clause};
    """
    df = pd.read_sql_query(query, conn, params=params)
    if not df.empty:
        df['Pct_Gasto_Pico'] = (df['Gasto_Pico_EUR'] / df['Gasto_Total_Periodo_EUR']) * 100.0
    return df


@st.cache_data(ttl=3600, show_spinner="🔄 Calculando reconto dinámico de empresas cometa...")
def obter_reconto_cometas_por_organismo(max_meses: int = 6, min_contratos: int = 4) -> dict:
    """Devolve un dicionario {id_entidade: total_empresas_cometa} cos parámetros escollidos."""
    conn = obter_conexion()
    query = """
        WITH stats AS (
            SELECT 
                c.nif_licitador AS nif,
                e.id_entidade,
                COUNT(c.id) AS Num_Contratos,
                COUNT(DISTINCT (c.ano || '-' || printf('%02d', c.mes))) AS Meses_Activos
            FROM contratos c
            JOIN entidades e ON c.id_entidade = e.id_entidade
            WHERE c.nif_licitador IS NOT NULL AND c.ano IS NOT NULL AND c.mes IS NOT NULL
            GROUP BY c.nif_licitador, e.id_entidade
        )
        SELECT id_entidade, COUNT(*) AS cnt_cometas
        FROM stats
        WHERE Num_Contratos >= ? AND Meses_Activos <= ?
        GROUP BY id_entidade;
    """
    df = pd.read_sql_query(query, conn, params=[min_contratos, max_meses])
    if not df.empty:
        return dict(zip(df['id_entidade'], df['cnt_cometas']))
    return {}


@st.cache_data(ttl=3600, show_spinner="🔄 Buscando empresas 'cometa'...")
def obter_empresas_cometa(max_meses: int = 6, min_contratos: int = 4, id_entidade: int = None, limite: int = 1000):
    """Identifica empresas con curta traxectoria pero alta concentración de contratos, permitindo filtrar por organismo."""
    conn = obter_conexion()
    params = []
    where_extra = ""
    
    if id_entidade is not None:
        where_extra = " AND c.id_entidade = ?"
        params.append(id_entidade)
        
    params.extend([min_contratos, max_meses, limite])

    query = f"""
        WITH stats AS (
            SELECT 
                c.nif_licitador AS nif,
                l.nome_canonical AS Licitador,
                e.nome_entidade AS Organismo_Principal,
                COUNT(c.id) AS Num_Contratos,
                SUM(c.importe_eur) AS Facturacion_Total_EUR,
                COUNT(DISTINCT (c.ano || '-' || printf('%02d', c.mes))) AS Meses_Activos,
                MIN(c.data_publicacion) AS Primeiro_Contrato
            FROM contratos c
            JOIN licitadores l ON c.nif_licitador = l.nif
            JOIN entidades e ON c.id_entidade = e.id_entidade
            WHERE c.nif_licitador IS NOT NULL AND c.ano IS NOT NULL AND c.mes IS NOT NULL {where_extra}
            GROUP BY c.nif_licitador, e.id_entidade
        )
        SELECT 
            nif AS NIF,
            Licitador,
            Organismo_Principal,
            Primeiro_Contrato,
            Num_Contratos,
            Facturacion_Total_EUR,
            Meses_Activos
        FROM stats
        WHERE Num_Contratos >= ? AND Meses_Activos <= ?
        ORDER BY Facturacion_Total_EUR DESC
        LIMIT ?;
    """
    df = pd.read_sql_query(query, conn, params=params)
    return df


@st.cache_data(ttl=3600, show_spinner="🔄 Buscando monopolios transversais...")
def obter_monopolios_transversais(termo_obxecto: str = None, min_organismos: int = 2, limite: int = 100):
    """Identifica provedores cunha dominancia superior ao 70% nun concepto ou obxecto."""
    conn = obter_conexion()
    params = []
    where_obx = ""
    if termo_obxecto:
        where_obx = "WHERE LOWER(c.obxecto) LIKE ?"
        params.append(f"%{termo_obxecto.lower()}%")

    query = f"""
        WITH base AS (
            SELECT 
                c.obxecto AS Obxecto_Contrato,
                l.nif AS NIF,
                l.nome_canonical AS Licitador,
                c.id_entidade,
                COUNT(c.id) AS cnt,
                SUM(c.importe_eur) AS imp
            FROM contratos c
            JOIN licitadores l ON c.nif_licitador = l.nif
            {where_obx}
            GROUP BY c.obxecto, l.nif, c.id_entidade
        ),
        totais_concepto AS (
            SELECT 
                Obxecto_Contrato,
                COUNT(DISTINCT id_entidade) AS Num_Organismos,
                SUM(cnt) AS Total_Contratos_Concepto,
                SUM(imp) AS Total_Gasto_Concepto
            FROM base
            GROUP BY Obxecto_Contrato
            HAVING Num_Organismos >= {int(min_organismos)}
        )
        SELECT 
            tc.Obxecto_Contrato AS Concepto,
            b.Licitador AS Dominante,
            b.NIF,
            tc.Num_Organismos AS Organismos_Implicados,
            SUM(b.cnt) AS Contratos_Licitador,
            tc.Total_Contratos_Concepto AS Contratos_Totais_Concepto,
            SUM(b.imp) AS Facturacion_Concepto_EUR,
            (SUM(b.imp) * 100.0 / tc.Total_Gasto_Concepto) AS Pct_Cuota_Mercado
        FROM base b
        JOIN totais_concepto tc ON b.Obxecto_Contrato = tc.Obxecto_Contrato
        GROUP BY tc.Obxecto_Contrato, b.NIF
        HAVING Pct_Cuota_Mercado >= 70.0
        ORDER BY tc.Num_Organismos DESC, Facturacion_Concepto_EUR DESC
        LIMIT ?;
    """
    params.append(limite)
    df = pd.read_sql_query(query, conn, params=params)
    return df