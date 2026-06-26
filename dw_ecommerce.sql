-- ============================================================
-- DATA WAREHOUSE - E-COMMERCE
-- Disciplina: Projeto de Banco de Dados
-- Modelo: Star Schema
-- Banco: MySQL
-- ============================================================

DROP DATABASE IF EXISTS dw_ecommerce;
CREATE DATABASE dw_ecommerce;
USE dw_ecommerce;

-- ============================================================
-- TABELA DIMENSÃO: CLIENTES
-- ============================================================
CREATE TABLE dim_clientes (
    cliente_sk INT AUTO_INCREMENT PRIMARY KEY,
    cliente_id INT NOT NULL,
    cliente_nome VARCHAR(100),
    regiao VARCHAR(50),

    UNIQUE KEY uk_cliente_id (cliente_id)
);

-- ============================================================
-- TABELA DIMENSÃO: PRODUTOS
-- ============================================================
CREATE TABLE dim_produtos (
    produto_sk INT AUTO_INCREMENT PRIMARY KEY,
    produto VARCHAR(100) NOT NULL,
    categoria VARCHAR(100),
    custo_unitario DECIMAL(10,2),

    UNIQUE KEY uk_produto (produto)
);

-- ============================================================
-- TABELA DIMENSÃO: DATAS
-- ============================================================
CREATE TABLE dim_datas (
    data_sk INT AUTO_INCREMENT PRIMARY KEY,
    data DATE NOT NULL,
    ano INT,
    mes INT,
    nome_mes VARCHAR(20),
    trimestre INT,

    UNIQUE KEY uk_data (data)
);

-- ============================================================
-- TABELA FATO: VENDAS
-- ============================================================
CREATE TABLE fato_vendas (
    venda_sk INT AUTO_INCREMENT PRIMARY KEY,
    id_venda INT NOT NULL,

    cliente_sk INT NOT NULL,
    produto_sk INT NOT NULL,
    data_sk INT NOT NULL,

    quantidade INT,
    preco_unitario DECIMAL(10,2),
    custo_unitario DECIMAL(10,2),

    receita DECIMAL(12,2),
    custo_total DECIMAL(12,2),
    lucro DECIMAL(12,2),

    FOREIGN KEY (cliente_sk) REFERENCES dim_clientes(cliente_sk),
    FOREIGN KEY (produto_sk) REFERENCES dim_produtos(produto_sk),
    FOREIGN KEY (data_sk) REFERENCES dim_datas(data_sk)
);

-- ============================================================
-- CONSULTAS DE VALIDAÇÃO
-- ============================================================

-- Total de registros por tabela
SELECT 'dim_clientes' AS tabela, COUNT(*) AS total FROM dim_clientes
UNION ALL
SELECT 'dim_produtos', COUNT(*) FROM dim_produtos
UNION ALL
SELECT 'dim_datas', COUNT(*) FROM dim_datas
UNION ALL
SELECT 'fato_vendas', COUNT(*) FROM fato_vendas;

-- Receita, custo e lucro geral
SELECT 
    SUM(receita) AS receita_total,
    SUM(custo_total) AS custo_total,
    SUM(lucro) AS lucro_total
FROM fato_vendas;

-- Receita por categoria
SELECT 
    p.categoria,
    SUM(f.receita) AS receita_total,
    SUM(f.lucro) AS lucro_total
FROM fato_vendas f
JOIN dim_produtos p ON f.produto_sk = p.produto_sk
GROUP BY p.categoria
ORDER BY receita_total DESC;

-- Receita por região
SELECT 
    c.regiao,
    SUM(f.receita) AS receita_total,
    SUM(f.lucro) AS lucro_total
FROM fato_vendas f
JOIN dim_clientes c ON f.cliente_sk = c.cliente_sk
GROUP BY c.regiao
ORDER BY receita_total DESC;
