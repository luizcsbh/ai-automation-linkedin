import streamlit as st
import pandas as pd
import re
import plotly.express as px
from pathlib import Path
from datetime import datetime

# Configuração da página - Tema Escuro e Premium
st.set_page_config(
    page_title="AI Automation LinkedIn - Insights",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilo Customizado para visual Premium
st.markdown("""
    <style>
    .main {
        background-color: #0e1117;
    }
    .stMetric {
        background-color: #1a1c24;
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #30363d;
    }
    .stPlotlyChart {
        border: 1px solid #30363d;
        border-radius: 10px;
        padding: 10px;
    }
    </style>
    """, unsafe_allow_html=True)

def parse_logs(log_path):
    """Analisa o arquivo de logs estruturado."""
    if not Path(log_path).exists():
        return pd.DataFrame()

    with open(log_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Regex flexível para capturar blocos [YYYY-MM-DD HH:mm:ss]
    # Ignora prefixos como "2024-03-27 10:00:00 | INFO | "
    pattern = r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]\s*\nVaga:\s*(.*?)\nEmpresa:\s*(.*?)\nATS Score:\s*(.*?)%\nCurriculo:\s*(.*?)\nMetodo:\s*(.*?)\nStatus:\s*(.*?)\n"
    
    matches = re.findall(pattern, content)
    
    data = []
    for m in matches:
        try:
            data.append({
                "Data": m[0],
                "Vaga": m[1].strip() if m[1].strip() else "N/A",
                "Empresa": m[2].strip() if m[2].strip() else "N/A",
                "ATS Score": float(m[3]),
                "Curriculo": m[4].strip(),
                "Metodo": m[5].strip(),
                "Status": m[6].strip()
            })
        except (ValueError, IndexError):
            continue
    
    return pd.DataFrame(data)

def main():
    st.title("🤖 LinkedIn Automation Dashboard")
    st.markdown("### Monitoramento em tempo real de candidaturas e performance ATS")

    log_path = "logs/applications.log"
    df = parse_logs(log_path)

    if df.empty:
        st.warning("Nenhum log de candidatura encontrado ainda. Inicie a automação primeiro!")
        return

    # --- Sidebar Filtros ---
    st.sidebar.header("Filtros")
    status_filter = st.sidebar.multiselect("Status", options=df["Status"].unique(), default=df["Status"].unique())
    empresa_filter = st.sidebar.text_input("Filtrar Empresa")

    filtered_df = df[df["Status"].isin(status_filter)]
    if empresa_filter:
        filtered_df = filtered_df[filtered_df["Empresa"].str.contains(empresa_filter, case=False)]

    # --- Métricas de Topo ---
    col1, col2, col3, col4 = st.columns(4)
    
    total_apps = len(df)
    success_apps = len(df[df["Status"] == "Enviado"])
    success_rate = (success_apps / total_apps * 100) if total_apps > 0 else 0
    avg_ats = df["ATS Score"].mean() if not df.empty else 0

    col1.metric("Total de Vagas", total_apps)
    col2.metric("Enviadas com Sucesso", success_apps)
    col3.metric("Taxa de Conversão", f"{success_rate:.1f}%")
    col4.metric("ATS Score Médio", f"{avg_ats:.1f}%")

    st.markdown("---")

    # --- Gráficos ---
    c1, c2 = st.columns(2)

    with c1:
        st.markdown("#### Distribuição por Status")
        status_counts = df["Status"].value_counts().reset_index()
        status_counts.columns = ["Status", "Quantidade"]
        fig_pie = px.pie(status_counts, values="Quantidade", names="Status", 
                         color_discrete_sequence=px.colors.qualitative.Set3,
                         hole=0.4)
        fig_pie.update_layout(template="plotly_dark", margin=dict(t=20, b=20, l=0, r=0))
        st.plotly_chart(fig_pie, use_container_width=True)

    with c2:
        st.markdown("#### Performance ATS Score")
        fig_hist = px.histogram(df, x="ATS Score", nbins=20, 
                                color_discrete_sequence=['#636EFA'],
                                labels={'ATS Score': 'Pontuação ATS (%)'})
        fig_hist.update_layout(template="plotly_dark", margin=dict(t=20, b=20, l=0, r=0))
        st.plotly_chart(fig_hist, use_container_width=True)

    # --- Tabela Detalhada ---
    st.markdown("#### Registro Detalhado de Candidaturas")
    st.dataframe(filtered_df.sort_values(by="Data", ascending=False), use_container_width=True)

    # --- Erros e Alertas ---
    st.markdown("---")
    st.markdown("#### 🚩 Erros Recentes no Sistema")
    
    with open(log_path, 'r', encoding='utf-8') as f:
        logs_raw = f.readlines()
    
    errors = [line.strip() for line in logs_raw if "ERROR" in line or "WARNING" in line]
    if errors:
        for err in errors[-10:]: # Mostra os últimos 10
            if "ERROR" in err:
                st.error(err)
            else:
                st.warning(err)
    else:
        st.success("Nenhum erro crítico detectado nos logs recentes.")

if __name__ == "__main__":
    main()
