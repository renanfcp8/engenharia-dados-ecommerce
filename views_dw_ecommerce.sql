USE dw_ecommerce;

CREATE OR REPLACE VIEW vw_vendas_geral AS
SELECT
    f.id_venda,

    -- Cliente
    c.cliente_id,
    c.cliente_nome,
    c.regiao,

    -- Produto
    p.produto AS nome_produto,
    p.categoria,

    -- Data
    d.data,
    d.ano,
    d.mes,
    d.nome_mes,
    d.trimestre,

    -- Métricas
    f.quantidade,
    f.preco_unitario,
    f.custo_unitario,
    f.receita,
    f.custo_total,
    f.lucro

FROM fato_vendas f

JOIN dim_clientes c
    ON f.cliente_sk = c.cliente_sk

JOIN dim_produtos p
    ON f.produto_sk = p.produto_sk

JOIN dim_datas d
    ON f.data_sk = d.data_sk;


CREATE OR REPLACE VIEW vw_lucro_regiao AS
SELECT
    c.regiao,

    COUNT(f.id_venda) AS total_vendas,

    SUM(f.receita) AS receita_total,

    SUM(f.custo_total) AS custo_total,

    SUM(f.lucro) AS lucro_total,

    ROUND(
        (SUM(f.lucro) / NULLIF(SUM(f.receita), 0)) * 100,
        2
    ) AS margem_lucro_percentual

FROM fato_vendas f

JOIN dim_clientes c
    ON f.cliente_sk = c.cliente_sk

GROUP BY c.regiao

ORDER BY lucro_total DESC;



CREATE OR REPLACE VIEW vw_top_clientes AS
SELECT
    c.cliente_id,

    c.cliente_nome,

    c.regiao,

    COUNT(f.id_venda) AS total_pedidos,

    SUM(f.quantidade) AS total_itens,

    SUM(f.receita) AS total_comprado,

    SUM(f.lucro) AS lucro_gerado,

    ROUND(
        AVG(f.receita),
        2
    ) AS ticket_medio

FROM fato_vendas f

JOIN dim_clientes c
    ON f.cliente_sk = c.cliente_sk

GROUP BY
    c.cliente_id,
    c.cliente_nome,
    c.regiao

ORDER BY total_comprado DESC;



SELECT * FROM vw_vendas_geral;

SELECT * FROM vw_lucro_regiao;

SELECT * FROM vw_top_clientes
LIMIT 10;