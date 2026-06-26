import pandas as pd
from sqlalchemy import create_engine, text
from datetime import date




CSV_PATH = "tabelao_ecommerce_carga_02.csv"

MYSQL_USER = "root"
MYSQL_PASSWORD = "mysql"
MYSQL_HOST = "localhost"
MYSQL_PORT = "3306"
MYSQL_DATABASE = "dw_ecommerce"

CONNECTION_STRING = (
    f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}"
    f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
)

engine = create_engine(CONNECTION_STRING)



def extract(csv_path: str) -> pd.DataFrame:
    print("Extraindo nova carga...")
    df = pd.read_csv(csv_path)
    print(f"Registros lidos no CSV: {len(df)}")
    return df


def transform(df: pd.DataFrame) -> pd.DataFrame:
    print("Tratando dados da nova carga...")

    df = df.copy()

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )


    required_columns = [
        "id_venda", "data", "cliente_id", "cliente_nome", "regiao",
        "produto_id", "produto", "categoria", "custo_unitario",
        "preco_unitario", "quantidade"
    ]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"Colunas ausentes no CSV: {missing}")

    # Datas
    df["data"] = pd.to_datetime(df["data"], errors="coerce")
    df = df.dropna(subset=["data"])

    # Numéricos
    df["id_venda"] = pd.to_numeric(df["id_venda"], errors="coerce")
    df["cliente_id"] = pd.to_numeric(df["cliente_id"], errors="coerce")
    df["produto_id"] = pd.to_numeric(df["produto_id"], errors="coerce")
    df["quantidade"] = pd.to_numeric(df["quantidade"], errors="coerce")
    df["preco_unitario"] = pd.to_numeric(df["preco_unitario"], errors="coerce")
    df["custo_unitario"] = pd.to_numeric(df["custo_unitario"], errors="coerce")


    df = df.dropna(subset=["id_venda", "cliente_id", "produto_id", "preco_unitario", "custo_unitario"])
    df["quantidade"] = df["quantidade"].fillna(1)

    df["id_venda"] = df["id_venda"].astype(int)
    df["cliente_id"] = df["cliente_id"].astype(int)
    df["produto_id"] = df["produto_id"].astype(int)
    df["quantidade"] = df["quantidade"].astype(int)


    for col in ["cliente_nome", "regiao", "produto", "categoria"]:
        df[col] = (
            df[col]
            .astype("string")
            .str.strip()
            .str.title()
        )

    df["regiao"] = df["regiao"].fillna("Não Informado")
    df["cliente_nome"] = df["cliente_nome"].fillna("Cliente Não Informado")

    df["categoria"] = df["categoria"].replace({
        "Acessorios": "Acessórios",
        "Moveis": "Móveis"
    })


    df["ano"] = df["data"].dt.year
    df["mes"] = df["data"].dt.month
    df["nome_mes"] = df["data"].dt.month_name()
    df["trimestre"] = df["data"].dt.quarter

    df["receita"] = df["quantidade"] * df["preco_unitario"]
    df["custo_total"] = df["quantidade"] * df["custo_unitario"]
    df["lucro"] = df["receita"] - df["custo_total"]

    print(f"Registros após tratamento: {len(df)}")
    return df



def read_table(table_name: str) -> pd.DataFrame:
    try:
        return pd.read_sql(f"SELECT * FROM {table_name}", engine)
    except Exception:
        return pd.DataFrame()


def insert_dataframe(df: pd.DataFrame, table_name: str):
    if df.empty:
        print(f"Nenhum registro para inserir em {table_name}.")
        return

    df.to_sql(table_name, engine, if_exists="append", index=False)
    print(f"{len(df)} registros inseridos em {table_name}.")



def load_dim_clientes_incremental(df: pd.DataFrame):
    print("Processando dim_clientes...")

    dim_existente = read_table("dim_clientes")

    novos_clientes = (
        df[["cliente_id", "cliente_nome", "regiao"]]
        .drop_duplicates(subset=["cliente_id"])
        .copy()
    )

    if not dim_existente.empty:
        ids_existentes = set(dim_existente["cliente_id"].astype(int))
        novos_clientes = novos_clientes[~novos_clientes["cliente_id"].isin(ids_existentes)]

    insert_dataframe(novos_clientes, "dim_clientes")


def load_dim_datas_incremental(df: pd.DataFrame):
    print("Processando dim_datas...")

    dim_existente = read_table("dim_datas")

    novas_datas = (
        df[["data", "ano", "mes", "nome_mes", "trimestre"]]
        .drop_duplicates(subset=["data"])
        .copy()
    )

    if not dim_existente.empty:
        datas_existentes = set(pd.to_datetime(dim_existente["data"]).dt.date)
        novas_datas = novas_datas[~novas_datas["data"].dt.date.isin(datas_existentes)]

    insert_dataframe(novas_datas, "dim_datas")



def load_dim_produtos_scd2(df: pd.DataFrame):
    print("Processando dim_produtos com SCD Type 2...")

    produtos_nova_carga = (
        df[["produto_id", "produto", "categoria", "custo_unitario"]]
        .drop_duplicates(subset=["produto_id"])
        .copy()
    )

    hoje = date.today()

    with engine.begin() as conn:
        for _, row in produtos_nova_carga.iterrows():
            produto_id = int(row["produto_id"])
            produto_nome = str(row["produto"])
            categoria = str(row["categoria"])
            custo = float(row["custo_unitario"])

            produto_atual = pd.read_sql(
                text("""
                    SELECT *
                    FROM dim_produtos
                    WHERE produto_id = :produto_id
                    AND atual = 'S'
                    LIMIT 1
                """),
                conn,
                params={"produto_id": produto_id}
            )

           
            if produto_atual.empty:
                conn.execute(
                    text("""
                        INSERT INTO dim_produtos
                        (produto_id, produto, categoria, custo_unitario, dt_inicio, dt_fim, atual)
                        VALUES
                        (:produto_id, :produto, :categoria, :custo_unitario, :dt_inicio, NULL, 'S')
                    """),
                    {
                        "produto_id": produto_id,
                        "produto": produto_nome,
                        "categoria": categoria,
                        "custo_unitario": custo,
                        "dt_inicio": hoje
                    }
                )
                print(f"Novo produto inserido: {produto_id} - {produto_nome}")
                continue

            atual = produto_atual.iloc[0]

            nome_mudou = str(atual["produto"]) != produto_nome
            categoria_mudou = str(atual["categoria"]) != categoria
            custo_mudou = round(float(atual["custo_unitario"]), 2) != round(custo, 2)

            
            if nome_mudou or categoria_mudou or custo_mudou:
                produto_sk_antigo = int(atual["produto_sk"])

                
                conn.execute(
                    text("""
                        UPDATE dim_produtos
                        SET atual = 'N',
                            dt_fim = :dt_fim
                        WHERE produto_sk = :produto_sk
                    """),
                    {
                        "dt_fim": hoje,
                        "produto_sk": produto_sk_antigo
                    }
                )

                conn.execute(
                    text("""
                        INSERT INTO dim_produtos
                        (produto_id, produto, categoria, custo_unitario, dt_inicio, dt_fim, atual)
                        VALUES
                        (:produto_id, :produto, :categoria, :custo_unitario, :dt_inicio, NULL, 'S')
                    """),
                    {
                        "produto_id": produto_id,
                        "produto": produto_nome,
                        "categoria": categoria,
                        "custo_unitario": custo,
                        "dt_inicio": hoje
                    }
                )

                print(f"Produto alterado. Histórico criado: {produto_id} - {produto_nome}")

            else:
                print(f"Produto sem alteração: {produto_id} - {produto_nome}")




def load_fato_vendas_incremental(df: pd.DataFrame):
    print("Processando fato_vendas incremental...")

    fato_existente = read_table("fato_vendas")

    if not fato_existente.empty:
        vendas_existentes = set(fato_existente["id_venda"].astype(int))
        df_novas_vendas = df[~df["id_venda"].isin(vendas_existentes)].copy()
    else:
        df_novas_vendas = df.copy()

    if df_novas_vendas.empty:
        print("Nenhuma venda nova para inserir.")
        return

    dim_clientes = pd.read_sql("SELECT cliente_sk, cliente_id FROM dim_clientes", engine)
    dim_datas = pd.read_sql("SELECT data_sk, data FROM dim_datas", engine)
    dim_produtos = pd.read_sql(
        "SELECT produto_sk, produto_id FROM dim_produtos WHERE atual = 'S'",
        engine
    )

    dim_datas["data"] = pd.to_datetime(dim_datas["data"])

    fato = df_novas_vendas.merge(
        dim_clientes,
        on="cliente_id",
        how="left"
    )

    fato = fato.merge(
        dim_produtos,
        on="produto_id",
        how="left"
    )

    fato = fato.merge(
        dim_datas,
        on="data",
        how="left"
    )

    problemas = fato[
        fato["cliente_sk"].isna() |
        fato["produto_sk"].isna() |
        fato["data_sk"].isna()
    ]

    if not problemas.empty:
        print("Atenção: existem vendas sem chave dimensional correspondente.")
        print(problemas[["id_venda", "cliente_id", "produto_id", "data"]])
        raise ValueError("Carga interrompida: existem chaves dimensionais ausentes.")

    fato_vendas = fato[[
        "id_venda",
        "cliente_sk",
        "produto_sk",
        "data_sk",
        "quantidade",
        "preco_unitario",
        "custo_unitario",
        "receita",
        "custo_total",
        "lucro"
    ]].copy()

    insert_dataframe(fato_vendas, "fato_vendas")



def validate_load():
    print("\nValidações finais:")

    queries = {
        "Total dim_clientes": "SELECT COUNT(*) AS total FROM dim_clientes",
        "Total dim_produtos": "SELECT COUNT(*) AS total FROM dim_produtos",
        "Produtos atuais": "SELECT COUNT(*) AS total FROM dim_produtos WHERE atual = 'S'",
        "Produtos históricos": "SELECT COUNT(*) AS total FROM dim_produtos WHERE atual = 'N'",
        "Total dim_datas": "SELECT COUNT(*) AS total FROM dim_datas",
        "Total fato_vendas": "SELECT COUNT(*) AS total FROM fato_vendas",
        "Vendas duplicadas": """
            SELECT COUNT(*) AS total
            FROM (
                SELECT id_venda
                FROM fato_vendas
                GROUP BY id_venda
                HAVING COUNT(*) > 1
            ) x
        """
    }

    for label, query in queries.items():
        result = pd.read_sql(query, engine)
        print(f"{label}: {result.iloc[0, 0]}")



def main():
    df_raw = extract(CSV_PATH)
    df = transform(df_raw)

    load_dim_clientes_incremental(df)
    load_dim_datas_incremental(df)

    load_dim_produtos_scd2(df)

    load_fato_vendas_incremental(df)

    validate_load()

    print("\nPipeline incremental concluído com sucesso!")


if __name__ == "__main__":
    main()
