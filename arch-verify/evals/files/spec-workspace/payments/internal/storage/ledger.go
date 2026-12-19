package storage

import (
	"example.com/payments/internal/core/domain"
	"example.com/payments/internal/core/usecase"
)

var _ = usecase.Charge
var _ domain.Money
