package port

import "example.com/billing/internal/core/domain"

type Store interface{ Put(domain.Invoice) error }
