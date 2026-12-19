package postgres

import (
	"database/sql"

	"example.com/orders/internal/domain"
)

type Repo struct{ DB *sql.DB }

func (r Repo) Save(domain.Order) error { return nil }
