package domain

import "gorm.io/gorm"

type Invoice struct {
	gorm.Model
	Total int
}
