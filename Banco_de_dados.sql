SET NAMES utf8mb4;
CREATE DATABASE IF NOT EXISTS coleira_pet CHARACTER SET utf8mb4;
USE coleira_pet;

-- Filhos primeiro, pais por último
DROP TABLE IF EXISTS pet_tutor;
DROP TABLE IF EXISTS notificacao;
DROP TABLE IF EXISTS agendamento;
DROP TABLE IF EXISTS historico_localizacao;
DROP TABLE IF EXISTS tutor_clinica;
DROP TABLE IF EXISTS horario_funcionamento;
DROP TABLE IF EXISTS clinica;
DROP TABLE IF EXISTS pet;
DROP TABLE IF EXISTS endereco;
DROP TABLE IF EXISTS contato_emergencia;
DROP TABLE IF EXISTS tutor;
DROP TABLE IF EXISTS usuario;


CREATE TABLE usuario (
  id_usuario INT AUTO_INCREMENT PRIMARY KEY,
  nome       VARCHAR(100) NOT NULL,
  email      VARCHAR(120) NOT NULL UNIQUE,
  telefone   CHAR(11)     NOT NULL,
  senha_hash VARCHAR(255) NOT NULL
);

CREATE TABLE tutor (
  id_tutor INT PRIMARY KEY,
  modo_fora_cidade BOOLEAN NOT NULL DEFAULT FALSE,
  FOREIGN KEY (id_tutor) REFERENCES usuario(id_usuario) ON DELETE CASCADE
);

CREATE TABLE contato_emergencia (
  id_contato INT NOT NULL,
  id_tutor   INT NOT NULL,
  parentesco ENUM('Pai','Mãe','Filho(a)','Amigo(a)','Cônjuge','Outros') NOT NULL,
  PRIMARY KEY (id_contato, id_tutor),
  FOREIGN KEY (id_contato) REFERENCES usuario(id_usuario) ON DELETE CASCADE,
  FOREIGN KEY (id_tutor)   REFERENCES tutor(id_tutor)     ON DELETE CASCADE
);

CREATE TABLE endereco (
  id_endereco INT AUTO_INCREMENT PRIMARY KEY,
  id_tutor    INT NOT NULL,
  cep         CHAR(8)      NOT NULL,
  logradouro  VARCHAR(150) NOT NULL,
  bairro      VARCHAR(80),
  numero      VARCHAR(10),
  cidade      VARCHAR(80)  NOT NULL,
  estado      CHAR(2)      NOT NULL,
  latitude    DECIMAL(9,6),
  longitude   DECIMAL(9,6),
  FOREIGN KEY (id_tutor) REFERENCES tutor(id_tutor) ON DELETE CASCADE
);

CREATE TABLE pet (
  id_coleira CHAR(9) PRIMARY KEY,
  nome       VARCHAR(60) NOT NULL,
  especie    VARCHAR(30),
  raca       VARCHAR(50),
  idade      TINYINT UNSIGNED
);

CREATE TABLE historico_localizacao (
  id_localizacao BIGINT AUTO_INCREMENT PRIMARY KEY,
  id_coleira     CHAR(9) NOT NULL,
  data_hora      DATETIME NOT NULL,
  latitude       DECIMAL(9,6) NOT NULL,
  longitude      DECIMAL(9,6) NOT NULL,
  FOREIGN KEY (id_coleira) REFERENCES pet(id_coleira) ON DELETE CASCADE,
  INDEX (id_coleira, data_hora)
);

CREATE TABLE clinica (
  id_clinica INT AUTO_INCREMENT PRIMARY KEY,
  nome       VARCHAR(100) NOT NULL,
  endereco   VARCHAR(200) NOT NULL,
  telefone   VARCHAR(20)
);

CREATE TABLE horario_funcionamento (
  id_clinica INT NOT NULL,
  dia_semana TINYINT NOT NULL,
  abre       TIME NOT NULL,
  fecha      TIME NOT NULL,
  PRIMARY KEY (id_clinica, dia_semana),
  FOREIGN KEY (id_clinica) REFERENCES clinica(id_clinica) ON DELETE CASCADE,
  CHECK (dia_semana BETWEEN 1 AND 7)
);

CREATE TABLE tutor_clinica (
  id_tutor   INT NOT NULL,
  id_clinica INT NOT NULL,
  PRIMARY KEY (id_tutor, id_clinica),
  FOREIGN KEY (id_tutor)   REFERENCES tutor(id_tutor)     ON DELETE CASCADE,
  FOREIGN KEY (id_clinica) REFERENCES clinica(id_clinica) ON DELETE CASCADE
);

CREATE TABLE agendamento (
  id_agendamento INT AUTO_INCREMENT PRIMARY KEY,
  id_tutor       INT NOT NULL,
  id_coleira     CHAR(9) NOT NULL,
  id_clinica     INT NOT NULL,
  data_hora      DATETIME NOT NULL,
  FOREIGN KEY (id_tutor)   REFERENCES tutor(id_tutor),
  FOREIGN KEY (id_coleira) REFERENCES pet(id_coleira),
  FOREIGN KEY (id_clinica) REFERENCES clinica(id_clinica),
  UNIQUE (id_clinica, data_hora)   -- evita dois agendamentos no mesmo horário
);

CREATE TABLE notificacao (
  id_notificacao  BIGINT AUTO_INCREMENT PRIMARY KEY,
  id_usuario      INT NOT NULL,        -- quem recebe
  id_tutor_origem INT NOT NULL,        -- de quem é o alerta
  id_coleira      CHAR(9) NULL,        -- pet envolvido (opcional)
  tipo            ENUM('SAIDA_RAIO','AVISO_CONTATO') NOT NULL,
  data_hora       DATETIME NOT NULL,
  mensagem        VARCHAR(255) NOT NULL,
  lida            BOOLEAN NOT NULL DEFAULT FALSE,
  FOREIGN KEY (id_usuario)      REFERENCES usuario(id_usuario) ON DELETE CASCADE,
  FOREIGN KEY (id_tutor_origem) REFERENCES tutor(id_tutor),
  FOREIGN KEY (id_coleira)      REFERENCES pet(id_coleira)
);

CREATE TABLE pet_tutor (
  id_coleira CHAR(9) NOT NULL,
  id_tutor   INT     NOT NULL,
  PRIMARY KEY (id_coleira, id_tutor),
  FOREIGN KEY (id_coleira) REFERENCES pet(id_coleira) ON DELETE CASCADE,
  FOREIGN KEY (id_tutor)   REFERENCES tutor(id_tutor) ON DELETE CASCADE
);

INSERT INTO usuario (nome, email, telefone, senha_hash)
VALUES ('Tutor Teste', 'tutor@teste.com', '43999999999',
        'pbkdf2_sha256$1500000$petfinderteste$qoaoyno1WS2Z1MRb3U/njpfICUb7WFSBjZ8ga3NEigQ=');
INSERT INTO tutor (id_tutor) VALUES (LAST_INSERT_ID());

INSERT INTO clinica (id_clinica, nome, endereco, telefone) VALUES
  (1, 'Clínica Veterinária São Francisco', 'Rua das Safiras, 156 - 58462-020',         '(44) 3523-1010'),
  (2, 'Clínica Veterinária Happy Pet',     'Rua Francisco de Abreu, 1798 - 58752-100', '(44) 3523-2020'),
  (3, 'Clínica Veterinária Campo Pets',    'Av. Joaquim Avundano, 336 - 54590-068',    '(44) 3523-3030'),
  (4, 'Clínica Veterinária Pet 24h',       'Av. das Rosas, 4256 - 57596-326',          '(44) 3523-4040'),
  (5, 'Clínica Veterinária Vida Animal',   'Rua das Acácias, 920 - 57210-340',         '(44) 3523-5050');
 
INSERT INTO horario_funcionamento (id_clinica, dia_semana, abre, fecha) VALUES
  -- 1. São Francisco: seg a sex 08h às 18h, sáb 08h às 12h (mesma regra da tela de agendamento)
  (1, 2, '08:00', '18:00'), (1, 3, '08:00', '18:00'), (1, 4, '08:00', '18:00'),
  (1, 5, '08:00', '18:00'), (1, 6, '08:00', '18:00'), (1, 7, '08:00', '12:00'),
 
  -- 2. Happy Pet: só plantão de fim de semana, então aparece FECHADA de segunda a sexta
  (2, 7, '08:00', '14:00'), (2, 1, '08:00', '14:00'),
 
  -- 3. Campo Pets: seg a sáb 07h30 às 19h30
  (3, 2, '07:30', '19:30'), (3, 3, '07:30', '19:30'), (3, 4, '07:30', '19:30'),
  (3, 5, '07:30', '19:30'), (3, 6, '07:30', '19:30'), (3, 7, '07:30', '19:30'),
 
  -- 4. Pet 24h: todos os dias, 24 horas (sempre ABERTA, inclusive em feriado)
  (4, 1, '00:00', '23:59'), (4, 2, '00:00', '23:59'), (4, 3, '00:00', '23:59'),
  (4, 4, '00:00', '23:59'), (4, 5, '00:00', '23:59'), (4, 6, '00:00', '23:59'),
  (4, 7, '00:00', '23:59'),
 
  -- 5. Vida Animal: seg a sex 13h às 20h, então aparece FECHADA de manhã e ABERTA à tarde
  (5, 2, '13:00', '20:00'), (5, 3, '13:00', '20:00'), (5, 4, '13:00', '20:00'),
  (5, 5, '13:00', '20:00'), (5, 6, '13:00', '20:00');
 
-- São Francisco como clínica favorita do usuário de teste (a estrela do Figma)
INSERT INTO tutor_clinica (id_tutor, id_clinica)
SELECT t.id_tutor, 1
FROM tutor t
JOIN usuario u ON u.id_usuario = t.id_tutor
WHERE u.email = 'tutor@teste.com';