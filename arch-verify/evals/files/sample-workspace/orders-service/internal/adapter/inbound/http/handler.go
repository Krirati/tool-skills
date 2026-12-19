package http

import (
	"net/http"

	"example.com/orders/internal/application"
)

type Handler struct{ UC application.PlaceOrder }

func (h Handler) ServeHTTP(w http.ResponseWriter, r *http.Request) {}
