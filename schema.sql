CREATE TABLE IF NOT EXISTS players (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_name VARCHAR(255),
    category VARCHAR(100),
    type VARCHAR(100),
    base_price INT,
    status VARCHAR(20) DEFAULT 'available',
    image_url VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS teams (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) UNIQUE,
    wallet BIGINT,
    password_hash VARCHAR(255),
    role VARCHAR(50) DEFAULT 'user'
);

CREATE TABLE IF NOT EXISTS purchases (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT,
    team_name VARCHAR(100),
    amount BIGINT,
    purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (player_id) REFERENCES players(id)
);

CREATE TABLE IF NOT EXISTS predictions (
    player_id INT PRIMARY KEY,
    model_sales INT,
    median BIGINT,
    low BIGINT,
    high BIGINT,
    mu DOUBLE,
    sd DOUBLE,
    predicted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
