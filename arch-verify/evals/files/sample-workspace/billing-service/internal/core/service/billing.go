package service

import (
	"example.com/billing/internal/adapters/outbound/pg"
	"example.com/billing/internal/core/domain"
)

func Bill(i domain.Invoice) error { return pg.Store{}.Put(i) }
