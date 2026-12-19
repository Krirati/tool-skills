package ports

import "example.com/orders/internal/domain"

type OrderRepository interface{ Save(domain.Order) error }
