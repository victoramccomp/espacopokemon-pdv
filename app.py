import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import uuid

# --- 1. BANCO DE DATOS E INICIALIZAÇÃO ---
def init_db():
    conn = sqlite3.connect('estoque.db')
    c = conn.cursor()
    # Tabela de Produtos
    c.execute('''CREATE TABLE IF NOT EXISTS produtos 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  descricao TEXT, fornecedor TEXT, 
                  valor_unitario REAL, valor_venda REAL, codigo_barras TEXT)''')
    
    # Migração: Garante que a coluna codigo_barras existe em bancos antigos
    try:
        c.execute('ALTER TABLE produtos ADD COLUMN codigo_barras TEXT')
    except sqlite3.OperationalError:
        pass

    # Tabela de Vendas
    c.execute('''CREATE TABLE IF NOT EXISTS vendas 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  id_venda TEXT, produto TEXT, fornecedor TEXT, 
                  quantidade INTEGER, valor_total REAL, 
                  custo_total REAL, data TEXT)''')
    conn.commit()
    conn.close()

init_db()

# Inicializa o carrinho na memória do navegador
if 'carrinho' not in st.session_state:
    st.session_state.carrinho = []

# Configuração visual da página
st.set_page_config(page_title="PDV Local Pro", layout="wide", page_icon="🛍️")

# Estilos Customizados (CSS) para layout "Slim"
st.markdown("""
    <style>
    .product-card {
        background-color: #ffffff;
        padding: 8px 12px;
        border-radius: 6px;
        border-left: 4px solid #007bff;
        box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        margin-bottom: 4px;
    }
    .stNumberInput div div input { text-align: center; }
    </style>
    """, unsafe_allow_html=True)

# --- 2. MENU LATERAL ---
st.sidebar.title("🚀 Menu PDV")
menu = ["🛒 Frente de Caixa", "📝 Cadastrar Produto", "📦 Gestão de Estoque", "📊 Relatórios"]
choice = st.sidebar.radio("Navegar:", menu)

# --- ABA: FRENTE DE CAIXA ---
if choice == "🛒 Frente de Caixa":
    st.header("🛒 Frente de Caixa")
    
    # Busca Híbrida (Nome ou Código)
    busca = st.text_input("Bipe o código ou digite o nome...", placeholder="Pesquisar...", key="busca_pdv", label_visibility="collapsed")

    if busca:
        conn = sqlite3.connect('estoque.db')
        query = "SELECT * FROM produtos WHERE codigo_barras = ? OR descricao LIKE ?"
        resultados = pd.read_sql_query(query, conn, params=(busca, f'%{busca}%'))
        conn.close()

        if not resultados.empty:
            for _, p in resultados.iterrows():
                col_info, col_qtd, col_add = st.columns([4, 1, 1.2])
                with col_info:
                    st.markdown(f"<div class='product-card'><b>{p['descricao']}</b><br><small>{p['fornecedor']} | <b>R$ {p['valor_venda']:.2f}</b></small></div>", unsafe_allow_html=True)
                with col_qtd:
                    qtd = st.number_input("Qtd", min_value=1, value=1, key=f"q_{p['id']}", label_visibility="collapsed")
                with col_add:
                    if st.button("➕ Adicionar", key=f"btn_{p['id']}", use_container_width=True):
                        st.session_state.carrinho.append({
                            "uuid": str(uuid.uuid4()), "produto": p['descricao'], "fornecedor": p['fornecedor'],
                            "quantidade": qtd, "valor_unit": p['valor_venda'], "custo_unit": p['valor_unitario'],
                            "subtotal": qtd * p['valor_venda'], "subtotal_custo": qtd * p['valor_unitario']
                        })
                        st.toast(f"✅ {p['descricao']} no carrinho!")
        else:
            st.error("Produto não localizado.")

    st.divider()
    st.subheader("📋 Pedido Atual")
    
    if st.session_state.carrinho:
        h1, h2, h3, h4, h5 = st.columns([3, 1, 1, 1, 0.5])
        h1.caption("ITEM"); h2.caption("QTD"); h3.caption("UNIT."); h4.caption("TOTAL"); h5.write("")

        for idx, item in enumerate(st.session_state.carrinho):
            r1, r2, r3, r4, r5 = st.columns([3, 1, 1, 1, 0.5])
            r1.write(item['produto']); r2.write(str(item['quantidade']))
            r3.write(f"R$ {item['valor_unit']:.2f}"); r4.write(f"**R$ {item['subtotal']:.2f}**")
            if r5.button("🗑️", key=f"del_{item['uuid']}"):
                st.session_state.carrinho.pop(idx)
                st.rerun()

        total_venda = sum(i['subtotal'] for i in st.session_state.carrinho)
        st.markdown(f"## TOTAL: R$ {total_venda:.2f}")
        
        if st.button("✅ FINALIZAR VENDA", type="primary", use_container_width=True):
            id_v = str(uuid.uuid4())[:8].upper()
            data_v = datetime.now().strftime("%d/%m/%Y %H:%M")
            conn = sqlite3.connect('estoque.db')
            for i in st.session_state.carrinho:
                conn.execute("INSERT INTO vendas (id_venda, produto, fornecedor, quantidade, valor_total, custo_total, data) VALUES (?,?,?,?,?,?,?)", 
                             (id_v, i['produto'], i['fornecedor'], i['quantidade'], i['subtotal'], i['subtotal_custo'], data_v))
            conn.commit(); conn.close()
            st.session_state.carrinho = []
            st.success(f"Venda {id_v} Finalizada!"); st.balloons(); st.rerun()
    else:
        st.info("Aguardando produtos...")

# --- ABA: CADASTRAR PRODUTO ---
elif choice == "📝 Cadastrar Produto":
    st.header("📝 Novo Cadastro")
    with st.form("form_cad", clear_on_submit=True):
        c1, c2 = st.columns(2)
        cod = c1.text_input("Código de Barras")
        nome = c2.text_input("Descrição do Produto")
        forn = c1.text_input("Fornecedor / Dono")
        v_c = c2.number_input("Custo de Repasse (R$)", min_value=0.0, format="%.2f")
        v_v = c1.number_input("Preço de Venda (R$)", min_value=0.0, format="%.2f")
        if st.form_submit_button("Salvar no Estoque"):
            if nome and forn:
                conn = sqlite3.connect('estoque.db')
                conn.execute("INSERT INTO produtos (codigo_barras, descricao, fornecedor, valor_unitario, valor_venda) VALUES (?,?,?,?,?)", (cod, nome, forn, v_c, v_v))
                conn.commit(); conn.close()
                st.success("Cadastrado com sucesso!")
            else:
                st.error("Campos Nome e Fornecedor são obrigatórios.")

# --- ABA: GESTÃO DE ESTOQUE ---
elif choice == "📦 Gestão de Estoque":
    st.header("📦 Gestão de Inventário")
    conn = sqlite3.connect('estoque.db')
    df = pd.read_sql_query("SELECT id, codigo_barras, descricao, fornecedor, valor_unitario, valor_venda FROM produtos", conn)
    conn.close()
    
    if not df.empty:
        # Reordena para Código de Barras aparecer primeiro
        df = df[['codigo_barras', 'descricao', 'fornecedor', 'valor_unitario', 'valor_venda', 'id']]
        
        # Tabela com ID oculto e Formatação Monetária
        st.dataframe(
            df, use_container_width=True, hide_index=True,
            column_config={
                "id": None, 
                "codigo_barras": "Cód. Barras",
                "valor_unitario": st.column_config.NumberColumn("Custo (R$)", format="R$ %.2f"),
                "valor_venda": st.column_config.NumberColumn("Venda (R$)", format="R$ %.2f"),
            }
        )
        
        st.divider()
        col_ed, col_rm = st.columns(2)
        
        with col_ed:
            st.subheader("✏️ Editar Registro")
            opcoes = {f"{r['descricao']} - {r['codigo_barras']}": r['id'] for _, r in df.iterrows()}
            sel_ed = st.selectbox("Escolha o produto para alterar", list(opcoes.keys()))
            id_ed = opcoes[sel_ed]
            p_atual = df[df['id'] == id_ed].iloc[0]
            
            with st.form("edicao_total"):
                f_cod = st.text_input("Código de Barras", value=str(p_atual['codigo_barras'] if p_atual['codigo_barras'] else ""))
                f_nom = st.text_input("Descrição", value=p_atual['descricao'])
                f_for = st.text_input("Fornecedor", value=p_atual['fornecedor'])
                f_cus = st.number_input("Custo Repasse", value=float(p_atual['valor_unitario']), format="%.2f")
                f_ven = st.number_input("Preço Venda", value=float(p_atual['valor_venda']), format="%.2f")
                if st.form_submit_button("Atualizar Produto"):
                    conn = sqlite3.connect('estoque.db')
                    conn.execute("UPDATE produtos SET codigo_barras=?, descricao=?, fornecedor=?, valor_unitario=?, valor_venda=? WHERE id=?", 
                                 (f_cod, f_nom, f_for, f_cus, f_ven, id_ed))
                    conn.commit(); conn.close()
                    st.success("Dados atualizados!"); st.rerun()
        
        with col_rm:
            st.subheader("🗑️ Remover do Banco")
            sel_rm = st.selectbox("Escolha o produto para apagar", list(opcoes.keys()), key="rm_box")
            confirm = st.checkbox("Confirmo a exclusão definitiva.")
            if st.button("❌ APAGAR PRODUTO"):
                if confirm:
                    conn = sqlite3.connect('estoque.db')
                    conn.execute("DELETE FROM produtos WHERE id=?", (opcoes[sel_rm],))
                    conn.commit(); conn.close()
                    st.success("Produto removido!"); st.rerun()
                else:
                    st.warning("Marque a confirmação para apagar.")
    else:
        st.info("O estoque está vazio.")

# --- ABA: RELATÓRIOS ---
elif choice == "📊 Relatórios":
    st.header("📊 Painel de Vendas")
    conn = sqlite3.connect('estoque.db')
    df_v = pd.read_sql_query("SELECT * FROM vendas", conn)
    conn.close()
    
    if not df_v.empty:
        v_bruta = df_v['valor_total'].sum(); v_repas = df_v['custo_total'].sum()
        c1, c2, c3 = st.columns(3)
        c1.metric("Faturamento", f"R$ {v_bruta:.2f}")
        c2.metric("Repasses", f"R$ {v_repas:.2f}")
        c3.metric("Lucro Líquido", f"R$ {v_bruta - v_repas:.2f}", delta_color="normal")
        
        st.write("### Fechamento por Fornecedor")
        res = df_v.groupby('fornecedor')['custo_total'].sum().reset_index()
        res.columns = ['Fornecedor', 'Total a Pagar']
        st.table(res.style.format({'Total a Pagar': 'R$ {:.2f}'}))
    else:
        st.info("Aguardando a primeira venda do dia!")