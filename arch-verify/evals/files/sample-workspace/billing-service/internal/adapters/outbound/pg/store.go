package pg

import "example.com/billing/internal/core/domain"

type Store struct{}

func (Store) Put(domain.Invoice) error { return nil }
