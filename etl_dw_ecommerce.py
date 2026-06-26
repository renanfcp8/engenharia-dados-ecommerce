import pandas as pd
from sqlalchemy import create_engine, text



CSV_PATH = "tabelao_dw_ecommerce_desafio.csv"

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
    print(f"Extraindo dados do CSV...")
    df = pd.read_csv(csv_path)
    print(f"Linhas extraidas: {len(df)}")
    return df



def transform(df: pd.DataFrame):
    print("Iniciando transformacao dos dados...")

    df = df.copy()


    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )


    df["data"] = pd.to_datetime(df["data"], errors="coerce")

    df = df.dropna(subset=["data"])


    df["quantidade"] = pd.to_numeric(df["quantidade"], errors="coerce")

    df["quantidade"] = df["quantidade"].fillna(1).astype(int)


    df["preco_unitario"] = pd.to_numeric(df["preco_unitario"], errors="coerce")
    df["custo_unitario"] = pd.to_numeric(df["custo_unitario"], errors="coerce")

    df = df.dropna(subset=["preco_unitario", "custo_unitario"])


    text_columns = ["cliente_nome", "regiao", "produto", "categoria"]

    for col in text_columns:
        df[col] = (
            df[col]
            .astype("string")
            .str.strip()
            .str.title()
        )

    
    df["categoria"] = df["categoria"].replace({
        "Acessorios": "Acessórios",
        "Moveis": "Móveis"
    })

    df["regiao"] = df["regiao"].fillna("Não Informado")
    df["cliente_nome"] = df["cliente_nome"].fillna("Cliente Não Informado")


    df["ano"] = df["data"].dt.year
    df["mes"] = df["data"].dt.month
    df["nome_mes"] = df["data"].dt.month_name()
    df["trimestre"] = df["data"].dt.quarter

    df["receita"] = df["quantidade"] * df["preco_unitario"]
    df["custo_total"] = df["quantidade"] * df["custo_unitario"]
    df["lucro"] = df["receita"] - df["custo_total"]


    dim_clientes = (
        df[["cliente_id", "cliente_nome", "regiao"]]
        .drop_duplicates(subset=["cliente_id"])
        .sort_values("cliente_id")
        .reset_index(drop=True)
    )

    dim_produtos = (
        df[["produto", "categoria", "custo_unitario"]]
        .drop_duplicates(subset=["produto"])
        .sort_values("produto")
        .reset_index(drop=True)
    )

    dim_datas = (
        df[["data", "ano", "mes", "nome_mes", "trimestre"]]
        .drop_duplicates(subset=["data"])
        .sort_values("data")
        .reset_index(drop=True)
    )


    dim_clientes["cliente_sk"] = range(1, len(dim_clientes) + 1)
    dim_produtos["produto_sk"] = range(1, len(dim_produtos) + 1)
    dim_datas["data_sk"] = range(1, len(dim_datas) + 1)


    fato = df.merge(
        dim_clientes[["cliente_id", "cliente_sk"]],
        on="cliente_id",
        how="left"
    )

    fato = fato.merge(
        dim_produtos[["produto", "produto_sk"]],
        on="produto",
        how="left"
    )

    fato = fato.merge(
        dim_datas[["data", "data_sk"]],
        on="data",
        how="left"
    )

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


    dim_clientes = dim_clientes[["cliente_sk", "cliente_id", "cliente_nome", "regiao"]]
    dim_produtos = dim_produtos[["produto_sk", "produto", "categoria", "custo_unitario"]]
    dim_datas = dim_datas[["data_sk", "data", "ano", "mes", "nome_mes", "trimestre"]]

    print("Transformação concluída.")
    print(f"Dim Clientes: {len(dim_clientes)}")
    print(f"Dim Produtos: {len(dim_produtos)}")
    print(f"Dim Datas: {len(dim_datas)}")
    print(f"Fato Vendas: {len(fato_vendas)}")

    return dim_clientes, dim_produtos, dim_datas, fato_vendas




def load(dim_clientes, dim_produtos, dim_datas, fato_vendas):
    print("Carregando dados no MySQL...")

    with engine.begin() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        conn.execute(text("TRUNCATE TABLE fato_vendas;"))
        conn.execute(text("TRUNCATE TABLE dim_clientes;"))
        conn.execute(text("TRUNCATE TABLE dim_produtos;"))
        conn.execute(text("TRUNCATE TABLE dim_datas;"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))

    dim_clientes.to_sql("dim_clientes", engine, if_exists="append", index=False)
    dim_produtos.to_sql("dim_produtos", engine, if_exists="append", index=False)
    dim_datas.to_sql("dim_datas", engine, if_exists="append", index=False)
    fato_vendas.to_sql("fato_vendas", engine, if_exists="append", index=False)

    print("Carga concluída com sucesso!")




def main():
    df_raw = extract(CSV_PATH)
    dim_clientes, dim_produtos, dim_datas, fato_vendas = transform(df_raw)
    load(dim_clientes, dim_produtos, dim_datas, fato_vendas)


if __name__ == "__main__":
    main()
