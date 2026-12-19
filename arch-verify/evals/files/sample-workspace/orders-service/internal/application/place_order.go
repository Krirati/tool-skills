package application

import (
	"example.com/orders/internal/domain"
	"example.com/orders/internal/ports"
)

type PlaceOrder struct{ Repo ports.OrderRepository }

func (p PlaceOrder) Run(o domain.Order) error { return p.Repo.Save(o) }
