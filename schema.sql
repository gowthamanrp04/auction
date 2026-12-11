CREATE TABLE players (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_name VARCHAR(255),
    category VARCHAR(100),
    type VARCHAR(100),
    base_price INT,
    status VARCHAR(20) DEFAULT 'available',
    image_url VARCHAR(500)
);

CREATE TABLE teams (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100),
    wallet BIGINT,
    password_hash VARCHAR(255),
    role VARCHAR(50) DEFAULT 'user'
);

CREATE TABLE purchases (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT,
    team_name VARCHAR(100),
    amount BIGINT,
    purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (player_id) REFERENCES players(id)
);
