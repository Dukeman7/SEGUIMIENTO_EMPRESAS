import io
from datetime import datetime, date
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from PIL import Image, ImageDraw, ImageFont

# ==============================================================================
# 1. CONFIGURACIÓN DE PÁGINA Y CONEXIÓN EN VIVO A GOOGLE SHEETS
# ==============================================================================
st.set_page_config(
    page_title="Calculadora Tasa BCV",
    page_icon="💱",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ID de la Google Sheet "Historico Dolar" (mantenida al día en Drive)
SHEET_ID = "1_z2yK2pYwYVVhc0DzvgDfap6YEE28A2PP9MwikCRDlE"
URL_XLSX = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=xlsx"

MESES_ES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}


def limpiar_numero_bcv(serie):
    """Convierte valores en formato español (935,4819) o numérico a float limpio."""
    if pd.api.types.is_numeric_dtype(serie):
        return pd.to_numeric(serie, errors="coerce")
    s = (
        serie.astype(str)
        .str.strip()
        .str.replace("Bs.", "", regex=False)
        .str.replace("$", "", regex=False)
        .str.replace("€", "", regex=False)
        .str.strip()
    )
    # Si tiene punto de miles y coma decimal (ej. 1.012,07), normaliza a 1012.07
    tiene_coma = s.str.contains(",", regex=False)
    s = s.where(~tiene_coma, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce")


@st.cache_data(ttl=600)  # Se refresca automáticamente cada 10 minutos desde Google Drive
def cargar_historico_bcv():
    """
    Lee 'CONSOLIDADO_HISTORICO' y 'Historico_Listado_001' de la Google Sheet,
    combina toda la serie histórica (2019–2026+) y devuelve un DataFrame ordenado.
    """
    xls = pd.ExcelFile(URL_XLSX)
    frames = []

    for hoja in ["CONSOLIDADO_HISTORICO", "Historico_Listado_001"]:
        if hoja not in xls.sheet_names:
            continue
        raw = pd.read_excel(xls, sheet_name=hoja)
        # Buscar dinámicamente la fila donde está el encabezado 'Fecha'
        header_idx = None
        for idx, row in raw.iterrows():
            vals = [str(v).strip().lower() for v in row.values if pd.notna(v)]
            if any("fecha" in v for v in vals) and any("usd" in v or "dolar" in v or "dólar" in v or "bcv" in v for v in vals):
                header_idx = idx
                break

        if header_idx is not None:
            df_h = raw.iloc[header_idx + 1 :].copy()
            df_h.columns = [str(c).strip() for c in raw.iloc[header_idx].values]
        else:
            df_h = raw.copy()

        # Detectar columnas de Fecha, USD y EUR
        col_fecha = next((c for c in df_h.columns if "fecha" in c.lower()), None)
        col_usd = next(
            (c for c in df_h.columns if any(k in c.lower() for k in ["usd", "dolar", "dólar", "tasa"]) and "var" not in c.lower() and "%" not in c.lower()),
            None,
        )
        col_eur = next(
            (c for c in df_h.columns if any(k in c.lower() for k in ["eur", "euro"]) and "var" not in c.lower() and "%" not in c.lower()),
            None,
        )

        if col_fecha and col_usd:
            sub = pd.DataFrame()
            sub["Fecha"] = pd.to_datetime(df_h[col_fecha], dayfirst=True, errors="coerce")
            sub["USD"] = limpiar_numero_bcv(df_h[col_usd])
            sub["EUR"] = limpiar_numero_bcv(df_h[col_eur]) if col_eur else pd.NA
            sub = sub.dropna(subset=["Fecha", "USD"])
            sub = sub[sub["USD"] > 0]
            frames.append(sub)

    if not frames:
        raise ValueError("No se pudieron detectar columnas de Fecha/Tasa en la Google Sheet.")

    df_all = pd.concat(frames, ignore_index=True)
    df_all["Fecha"] = df_all["Fecha"].dt.normalize()
    # Priorizar los registros más recientes (Historico_Listado_001) en caso de fechas solapadas
    df_all = df_all.drop_duplicates(subset=["Fecha"], keep="last").sort_values("Fecha").reset_index(drop=True)
    return df_all


def formato_bs(valor):
    """Formatea un número en estilo venezolano: 935,4819 Bs."""
    if pd.isna(valor):
        return "N/D"
    return f"{valor:,.4f}".replace(",", "X").replace(".", ",").replace("X", ".") + " Bs."


# ==============================================================================
# 2. ESTILO VISUAL (FIEL AL BOCETO DE CAJAS Y BORDES LIMPIOS)
# ==============================================================================
st.markdown(
    """
    <style>
    .block-container {
        max-width: 520px;
        padding-top: 1.2rem;
        padding-bottom: 2rem;
    }
    .marco-app {
        border: 1.5px solid #4B5563;
        border-radius: 10px;
        padding: 18px 18px 14px 18px;
        background-color: #111317;
    }
    .titulo-app {
        text-align: center;
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        color: #F9FAFB;
        margin-bottom: 14px;
        border-bottom: 1px solid #2D333B;
        padding-bottom: 10px;
    }
    .lbl-caja {
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        color: #9CA3AF;
        margin-bottom: 4px;
        text-transform: uppercase;
    }
    .caja-valor {
        border: 1.5px solid #6B7280;
        border-radius: 6px;
        padding: 9px 12px;
        background-color: #181B20;
        color: #F9FAFB;
        font-size: 1.15rem;
        font-weight: 700;
        text-align: center;
        margin-bottom: 10px;
    }
    .caja-destacada {
        border: 1.5px solid #10B981;
        background-color: #0F241E;
        color: #34D399;
    }
    .sub-nota {
        font-size: 0.74rem;
        color: #9CA3AF;
        text-align: center;
        margin-top: -6px;
        margin-bottom: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==============================================================================
# 3. RENDERIZADO DE TARJETA EN JPG (PARA DESCARGAR / COMPARTIR EN WHATSAPP)
# ==============================================================================
def generar_tarjeta_jpg(moneda, tasa_hoy, fecha_hoy_str, tasa_dia, fecha_dia_str, prom_mes, mes_nombre, anio_sel):
    W, H = 640, 520
    img = Image.new("RGB", (W, H), "#111317")
    draw = ImageDraw.Draw(img)

    try:
        f_tit = ImageFont.truetype("segoeuib.ttf", 24)
        f_lbl = ImageFont.truetype("segoeuib.ttf", 15)
        f_val = ImageFont.truetype("segoeuib.ttf", 22)
        f_sub = ImageFont.truetype("segoeui.ttf", 14)
    except OSError:
        f_tit = f_lbl = f_val = f_sub = ImageFont.load_default()

    # Marco exterior blanco/gris como en tu diagrama
    draw.rectangle([18, 18, W - 18, H - 18], outline="#D1D5DB", width=2)

    tit = f"CALCULADORA TASA BCV ({moneda})"
    tb = draw.textbbox((0, 0), tit, font=f_tit)
    draw.text(((W - (tb[2] - tb[0])) / 2, 36), tit, fill="#F9FAFB", font=f_tit)

    def caja(x, y, w, h, etiqueta, valor, borde="#9CA3AF", color_txt="#F9FAFB"):
        draw.text((x, y), etiqueta, fill="#D1D5DB", font=f_lbl)
        draw.rectangle([x, y + 24, x + w, y + 24 + h], outline=borde, width=2, fill="#181B20")
        vb = draw.textbbox((0, 0), valor, font=f_val)
        draw.text((x + (w - (vb[2] - vb[0])) / 2, y + 24 + (h - (vb[3] - vb[1])) / 2 - 2), valor, fill=color_txt, font=f_val)

    # Fila 1: TASA DE HOY | FECHA HOY
    caja(44, 95, 265, 50, "TASA DE HOY", tasa_hoy, borde="#34D399", color_txt="#34D399")
    caja(331, 95, 265, 50, "FECHA HOY", fecha_hoy_str)

    # Fila 2: TASA AL DÍA | FECHA DÍA
    caja(44, 195, 265, 50, "TASA AL DÍA", tasa_dia)
    caja(331, 195, 265, 50, "FECHA DÍA", fecha_dia_str)

    # Fila 3: PROMEDIO MES | MES | AÑO
    caja(44, 295, 265, 50, "PROMEDIO MES", prom_mes, borde="#60A5FA", color_txt="#93C5FD")
    caja(331, 295, 145, 50, "MES", mes_nombre.upper())
    caja(491, 295, 105, 50, "AÑO", str(anio_sel))

    pie = f"Fuente: BCV / Histórico Dólar • Generado {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    pb = draw.textbbox((0, 0), pie, font=f_sub)
    draw.text(((W - (pb[2] - pb[0])) / 2, H - 52), pie, fill="#9CA3AF", font=f_sub)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


# ==============================================================================
# 4. INTERFAZ PRINCIPAL (SIGUIENDO TU DIAGRAMA BLOQUE A BLOQUE)
# ==============================================================================
try:
    df = cargar_historico_bcv()
except Exception as e:
    st.error(f"No se pudo conectar con la Google Sheet 'Historico Dolar': {e}")
    st.stop()

# Barra superior minimalista: Moneda (USD/EUR) + Botón refrescar datos
col_m1, col_m2 = st.columns([3, 1])
with col_m1:
    moneda = st.radio("Divisa oficial BCV", ["USD", "EUR"], horizontal=True, label_visibility="collapsed")
with col_m2:
    if st.button("🔄 Actualizar", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

df_valid = df.dropna(subset=[moneda]).reset_index(drop=True)
ultima_fila = df_valid.iloc[-1]
tasa_hoy_val = float(ultima_fila[moneda])
fecha_hoy_dt = ultima_fila["Fecha"].date()

# Estado inicial para navegación con cursores en FECHA DÍA
if "idx_fecha" not in st.session_state:
    st.session_state.idx_fecha = len(df_valid) - 1
st.session_state.idx_fecha = max(0, min(st.session_state.idx_fecha, len(df_valid) - 1))

st.markdown('<div class="marco-app">', unsafe_allow_html=True)
st.markdown(f'<div class="titulo-app">CALCULADORA TASA BCV ({moneda})</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# BLOQUE 1: TASA DE HOY  |  FECHA HOY
# ------------------------------------------------------------------------------
c1, c2 = st.columns(2)
with c1:
    st.markdown('<div class="lbl-caja">TASA DE HOY</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="caja-valor caja-destacada">{formato_bs(tasa_hoy_val)}</div>', unsafe_allow_html=True)
with c2:
    st.markdown('<div class="lbl-caja">FECHA HOY</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="caja-valor">{fecha_hoy_dt.strftime("%d/%m/%Y")}</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# BLOQUE 2: TASA AL DÍA  |  FECHA DÍA (con calendario + cursores ◀ ▶)
# ------------------------------------------------------------------------------
c3, c4 = st.columns(2)
with c4:
    st.markdown('<div class="lbl-caja">FECHA DÍA</div>', unsafe_allow_html=True)
    sub_b1, sub_date, sub_b2 = st.columns([1, 3.2, 1])
    with sub_b1:
        if st.button("◀", key="prev_day", use_container_width=True) and st.session_state.idx_fecha > 0:
            st.session_state.idx_fecha -= 1
    with sub_b2:
        if st.button("▶", key="next_day", use_container_width=True) and st.session_state.idx_fecha < len(df_valid) - 1:
            st.session_state.idx_fecha += 1

    fecha_actual_sel = df_valid.iloc[st.session_state.idx_fecha]["Fecha"].date()
    with sub_date:
        fecha_elegida = st.date_input(
            "Fecha",
            value=fecha_actual_sel,
            min_value=df_valid["Fecha"].min().date(),
            max_value=df_valid["Fecha"].max().date(),
            format="DD/MM/YYYY",
            label_visibility="collapsed",
        )
        # Sincronizar si el usuario eligió una fecha en el calendario
        if fecha_elegida != fecha_actual_sel:
            ts_elegida = pd.Timestamp(fecha_elegida)
            # Busca la fecha exacta o el día hábil inmediato anterior si fue fin de semana/feriado
            coincidencias = df_valid[df_valid["Fecha"] <= ts_elegida]
            if not coincidencias.empty:
                st.session_state.idx_fecha = int(coincidencias.index[-1])

fila_dia = df_valid.iloc[st.session_state.idx_fecha]
tasa_dia_val = float(fila_dia[moneda])
fecha_efectiva_dia = fila_dia["Fecha"].date()

with c3:
    st.markdown('<div class="lbl-caja">TASA AL DÍA</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="caja-valor">{formato_bs(tasa_dia_val)}</div>', unsafe_allow_html=True)
    if fecha_elegida != fecha_efectiva_dia:
        st.markdown(
            f'<div class="sub-nota">Hábil BCV aplicado: {fecha_efectiva_dia.strftime("%d/%m/%Y")}</div>',
            unsafe_allow_html=True,
        )

# ------------------------------------------------------------------------------
# BLOQUE 3: PROMEDIO MES  |  MES  |  AÑO
# ------------------------------------------------------------------------------
c5, c6, c7 = st.columns([2.2, 1.3, 1.2])
anios_disp = sorted(df_valid["Fecha"].dt.year.unique(), reverse=True)
with c7:
    st.markdown('<div class="lbl-caja">AÑO</div>', unsafe_allow_html=True)
    anio_sel = st.selectbox("Año", anios_disp, index=0, label_visibility="collapsed")

meses_disp = sorted(df_valid[df_valid["Fecha"].dt.year == anio_sel]["Fecha"].dt.month.unique(), reverse=True)
with c6:
    st.markdown('<div class="lbl-caja">MES</div>', unsafe_allow_html=True)
    mes_sel = st.selectbox(
        "Mes",
        meses_disp,
        index=0,
        format_func=lambda m: MESES_ES[m][:3].upper(),
        label_visibility="collapsed",
    )

df_mes = df_valid[(df_valid["Fecha"].dt.year == anio_sel) & (df_valid["Fecha"].dt.month == mes_sel)]
prom_mes_val = float(df_mes[moneda].mean()) if not df_mes.empty else float("nan")
prom_anio_val = float(df_valid[df_valid["Fecha"].dt.year == anio_sel][moneda].mean())

with c5:
    st.markdown('<div class="lbl-caja">PROMEDIO MES</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="caja-valor">{formato_bs(prom_mes_val)}</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="sub-nota">Prom. Año {anio_sel}: {formato_bs(prom_anio_val)} ({len(df_mes)} días)</div>',
        unsafe_allow_html=True,
    )

# ------------------------------------------------------------------------------
# BLOQUE 4: GRÁFICO ÚLTIMOS 6 MESES
# ------------------------------------------------------------------------------
st.markdown('<div class="lbl-caja" style="margin-top:6px;">GRÁFICO ÚLTIMOS 6 MESES</div>', unsafe_allow_html=True)
fecha_corte_6m = df_valid["Fecha"].max() - pd.DateOffset(months=6)
df_6m = df_valid[df_valid["Fecha"] >= fecha_corte_6m].copy()

fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=df_6m["Fecha"],
        y=df_6m[moneda],
        mode="lines",
        line=dict(color="#34D399", width=2.4),
        fill="tozeroy",
        fillcolor="rgba(52, 211, 153, 0.12)",
        hovertemplate="<b>%{x|%d/%m/%Y}</b><br>Tasa: %{y:,.4f} Bs.<extra></extra>",
    )
)
# Punto resaltado de la FECHA DÍA seleccionada si cae dentro de los 6 meses
if fila_dia["Fecha"] >= fecha_corte_6m:
    fig.add_trace(
        go.Scatter(
            x=[fila_dia["Fecha"]],
            y=[tasa_dia_val],
            mode="markers",
            marker=dict(color="#FBBF24", size=9, line=dict(color="#111317", width=1.5)),
            hovertemplate="<b>Seleccionado: %{x|%d/%m/%Y}</b><br>%{y:,.4f} Bs.<extra></extra>",
        )
    )

fig.update_layout(
    height=230,
    margin=dict(l=8, r=8, t=10, b=8),
    paper_bgcolor="#181B20",
    plot_bgcolor="#181B20",
    showlegend=False,
    xaxis=dict(showgrid=False, color="#9CA3AF", tickformat="%b %y"),
    yaxis=dict(showgrid=True, gridcolor="#2D333B", color="#9CA3AF", side="right"),
)
st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

# ------------------------------------------------------------------------------
# BLOQUE 5: EXPORTACIÓN RÁPIDA (JPG Y TEXTO LISTO PARA COPIAR)
# ------------------------------------------------------------------------------
jpg_bytes = generar_tarjeta_jpg(
    moneda=moneda,
    tasa_hoy=formato_bs(tasa_hoy_val),
    fecha_hoy_str=fecha_hoy_dt.strftime("%d/%m/%Y"),
    tasa_dia=formato_bs(tasa_dia_val),
    fecha_dia_str=fecha_efectiva_dia.strftime("%d/%m/%Y"),
    prom_mes=formato_bs(prom_mes_val),
    mes_nombre=MESES_ES[mes_sel],
    anio_sel=anio_sel,
)

st.download_button(
    label="💾 Descargar Tarjeta JPG",
    data=jpg_bytes,
    file_name=f"Tasa_BCV_{moneda}_{fecha_efectiva_dia.strftime('%Y%m%d')}.jpg",
    mime="image/jpeg",
    use_container_width=True,
)

with st.expander("📋 Ver texto listo para copiar (WhatsApp / Facturación)"):
    resumen_txt = (
        f"Tasa Oficial BCV ({moneda})\n"
        f"• Tasa de Hoy ({fecha_hoy_dt.strftime('%d/%m/%Y')}): {formato_bs(tasa_hoy_val)}\n"
        f"• Tasa al {fecha_efectiva_dia.strftime('%d/%m/%Y')}: {formato_bs(tasa_dia_val)}\n"
        f"• Promedio {MESES_ES[mes_sel]} {anio_sel}: {formato_bs(prom_mes_val)}"
    )
    st.code(resumen_txt, language="text")

st.markdown("</div>", unsafe_allow_html=True)
